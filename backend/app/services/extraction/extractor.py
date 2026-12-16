import csv
import hashlib
import io
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import pdfplumber
import pypdfium2 as pdfium
from docx import Document as DocxDocument

from app.core.config import settings
from app.services.ocr.ocr_service import ocr_service


@dataclass
class ExtractedPageData:
    page_number: int
    section_title: str
    raw_text: str
    ocr_text: str
    text_content: str
    tables_json: List[Dict[str, Any]] = field(default_factory=list)
    entities_json: Dict[str, List[str]] = field(default_factory=dict)
    page_hash: str = ""
    used_ocr: bool = False
    ocr_confidence: float = 0.0
    ocr_time_ms: float = 0.0


@dataclass
class ExtractedDocumentResult:
    page_count: int
    ocr_pages_count: int
    total_ocr_time_ms: float
    metadata: Dict[str, Any]
    pages: List[ExtractedPageData]


HEADING_RE = re.compile(
    r"^(?:(?:section|chapter|article|part|appendix|schedule)\s+[\dA-Za-z.\-]+.*|[A-Z][A-Z0-9\s,&:\-]{4,70}|\d+(?:\.\d+){0,3}\s+[A-Z][^\n]{3,80})$"
)
DATE_SNIPPET_RE = re.compile(
    r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2},?\s+\d{4}|FY\s*\d{4}(?:-\d{2,4})?|Q[1-4]\s*\d{4})\b",
    re.IGNORECASE,
)
MONEY_SNIPPET_RE = re.compile(
    r"(?:₹|Rs\.?|INR|USD|\$|EUR|€|GBP|£)\s*[\d,]+(?:\.\d+)?(?:\s*(?:lakh|lakhs|crore|crores|million|billion|thousand|M|B|K))?",
    re.IGNORECASE,
)
ID_SNIPPET_RE = re.compile(r"\b(?:[A-Z]{2,6}-\d{2,6}(?:-[A-Z0-9]+)?|Clause\s+\d+(?:\.\d+)*)\b")


def _detect_section_heading(text: str, prev_heading: str) -> str:
    for line in text.splitlines()[:12]:
        clean = line.strip()
        if 4 <= len(clean) <= 90 and HEADING_RE.match(clean):
            return clean
    return prev_heading


def _extract_quick_entities(text: str) -> Dict[str, List[str]]:
    dates = list(dict.fromkeys(m.group(0).strip() for m in DATE_SNIPPET_RE.finditer(text)))[:15]
    amounts = list(dict.fromkeys(m.group(0).strip() for m in MONEY_SNIPPET_RE.finditer(text)))[:15]
    identifiers = list(dict.fromkeys(m.group(0).strip() for m in ID_SNIPPET_RE.finditer(text)))[:15]
    return {"dates": dates, "amounts": amounts, "identifiers": identifiers}


def _normalize_page_hash(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text.strip().lower())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest() if normalized else ""


def _table_to_text(table: Dict[str, Any]) -> str:
    headers = table.get("headers", [])
    rows = table.get("rows", [])
    lines = []
    if headers:
        lines.append(" | ".join(headers))
    for r in rows[:40]:
        lines.append(" | ".join(r))
    return "\n".join(lines)


class DocumentExtractor:
    """Page-aware multi-format extractor using PDFium + pdfplumber + OCR."""

    def extract(
        self,
        file_path: str,
        file_type: str,
        progress_cb: Optional[Callable[[str, float], None]] = None,
    ) -> ExtractedDocumentResult:
        ext = file_type.lower()
        if ext == ".pdf":
            return self._extract_pdf(file_path, progress_cb)
        if ext == ".docx":
            return self._extract_docx(file_path, progress_cb)
        if ext == ".csv":
            return self._extract_csv(file_path, progress_cb)
        if ext == ".txt":
            return self._extract_txt(file_path, progress_cb)
        raise ValueError(f"Unsupported file extension: {ext}")

    def _extract_pdf(
        self,
        file_path: str,
        progress_cb: Optional[Callable[[str, float], None]] = None,
    ) -> ExtractedDocumentResult:
        try:
            pdf_doc = pdfium.PdfDocument(file_path)
        except Exception as exc:
            msg = str(exc)
            if "password" in msg.lower():
                raise ValueError("PDF is password-protected / encrypted and cannot be processed.") from exc
            raise ValueError(f"Unable to open PDF (possibly corrupted): {exc}") from exc

        total_pages = len(pdf_doc)
        if total_pages == 0:
            pdf_doc.close()
            raise ValueError("PDF contains zero pages.")

        try:
            raw_meta = pdf_doc.get_metadata_dict() or {}
        except Exception:
            raw_meta = {}

        metadata = {
            "title": raw_meta.get("Title") or Path(file_path).stem,
            "author": raw_meta.get("Author") or "",
            "subject": raw_meta.get("Subject") or "",
            "creator": raw_meta.get("Creator") or "",
            "page_count": total_pages,
        }

        pages: List[ExtractedPageData] = []
        ocr_pages_count = 0
        total_ocr_ms = 0.0
        prev_heading = ""
        plumber_doc = None

        try:
            for idx in range(total_pages):
                page_num = idx + 1
                page = pdf_doc[idx]
                textpage = page.get_textpage()
                raw_text = (textpage.get_text_range() or "").replace("\r\n", "\n").strip()
                textpage.close()

                # Extract tables via pdfplumber selectively on pages with explicit table markers (fast at 1,000+ page scale)
                tables: List[Dict[str, Any]] = []
                if "|" in raw_text or "\t" in raw_text or re.search(r"(?:Table\s+\d+|Budget Line Item|Audit Item|Line Item|Reported Value)", raw_text, re.I):
                    try:
                        if plumber_doc is None:
                            plumber_doc = pdfplumber.open(file_path)
                        p_page = plumber_doc.pages[idx]
                        if p_page.lines or p_page.rects:
                            for t_idx, tbl in enumerate(p_page.extract_tables() or []):
                                clean_rows = [
                                    [str(c).strip() if c else "" for c in r]
                                    for r in tbl
                                    if any(c and str(c).strip() for c in r)
                                ]
                                if len(clean_rows) >= 2:
                                    tables.append({
                                        "table_index": t_idx + 1,
                                        "headers": clean_rows[0],
                                        "rows": clean_rows[1:],
                                        "row_count": len(clean_rows) - 1,
                                    })
                    except Exception:
                        pass

                ocr_text = ""
                used_ocr = False
                ocr_conf = 0.0
                page_ocr_ms = 0.0

                needs_ocr = len(raw_text) < settings.OCR_MIN_TEXT_THRESHOLD
                if needs_ocr:
                    if progress_cb and (page_num == 1 or page_num % 10 == 0):
                        progress_cb("OCR Processing", round(15.0 + (page_num / total_pages) * 40.0, 1))
                    t0 = time.perf_counter()
                    scale = settings.OCR_DPI / 72.0
                    bitmap = page.render(scale=scale)
                    pil_img = bitmap.to_pil()
                    bitmap.close()
                    ocr_text, ocr_conf, _engine = ocr_service.ocr_image(pil_img)
                    page_ocr_ms = (time.perf_counter() - t0) * 1000.0
                    total_ocr_ms += page_ocr_ms
                    if ocr_text:
                        used_ocr = True
                        ocr_pages_count += 1

                page.close()

                combined = raw_text
                if ocr_text:
                    combined = f"{raw_text}\n{ocr_text}".strip() if raw_text else ocr_text

                if tables:
                    table_texts = [f"[Table {t['table_index']}]\n{_table_to_text(t)}" for t in tables]
                    combined = f"{combined}\n\n" + "\n\n".join(table_texts) if combined else "\n\n".join(table_texts)

                prev_heading = _detect_section_heading(combined, prev_heading)
                entities = _extract_quick_entities(combined)
                page_hash = _normalize_page_hash(combined)

                pages.append(
                    ExtractedPageData(
                        page_number=page_num,
                        section_title=prev_heading,
                        raw_text=raw_text,
                        ocr_text=ocr_text,
                        text_content=combined,
                        tables_json=tables,
                        entities_json=entities,
                        page_hash=page_hash,
                        used_ocr=used_ocr,
                        ocr_confidence=ocr_conf,
                        ocr_time_ms=round(page_ocr_ms, 2),
                    )
                )

                if progress_cb and (page_num % 50 == 0 or page_num == total_pages):
                    stage = "OCR Processing" if used_ocr else "Extracting"
                    progress_cb(stage, round(10.0 + (page_num / total_pages) * 45.0, 1))
        finally:
            if plumber_doc is not None:
                plumber_doc.close()
            pdf_doc.close()

        return ExtractedDocumentResult(
            page_count=total_pages,
            ocr_pages_count=ocr_pages_count,
            total_ocr_time_ms=round(total_ocr_ms, 2),
            metadata=metadata,
            pages=pages,
        )

    def _extract_docx(
        self,
        file_path: str,
        progress_cb: Optional[Callable[[str, float], None]] = None,
    ) -> ExtractedDocumentResult:
        try:
            doc = DocxDocument(file_path)
        except Exception as exc:
            raise ValueError(f"Unable to read DOCX file: {exc}") from exc

        blocks: List[str] = []
        current_heading = Path(file_path).stem
        for para in doc.paragraphs:
            txt = para.text.strip()
            if txt:
                if para.style and para.style.name and "Heading" in para.style.name:
                    blocks.append(f"\n## {txt}")
                else:
                    blocks.append(txt)

        tables_extracted: List[Dict[str, Any]] = []
        for t_idx, table in enumerate(doc.tables):
            rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
            if len(rows) >= 2:
                tbl_dict = {
                    "table_index": t_idx + 1,
                    "headers": rows[0],
                    "rows": rows[1:],
                    "row_count": len(rows) - 1,
                }
                tables_extracted.append(tbl_dict)
                blocks.append(f"[Table {t_idx + 1}]\n{_table_to_text(tbl_dict)}")

        full_text = "\n".join(blocks).strip()
        if not full_text:
            raise ValueError("DOCX file contains no extractable text.")

        pages = self._chunk_text_into_virtual_pages(full_text, tables_extracted, current_heading)
        if progress_cb:
            progress_cb("Extracting", 55.0)

        return ExtractedDocumentResult(
            page_count=len(pages),
            ocr_pages_count=0,
            total_ocr_time_ms=0.0,
            metadata={"title": Path(file_path).stem, "format": "docx", "page_count": len(pages)},
            pages=pages,
        )

    def _extract_txt(
        self,
        file_path: str,
        progress_cb: Optional[Callable[[str, float], None]] = None,
    ) -> ExtractedDocumentResult:
        raw = Path(file_path).read_bytes()
        text = raw.decode("utf-8", errors="replace").strip()
        if not text:
            raise ValueError("TXT file is empty.")
        pages = self._chunk_text_into_virtual_pages(text, [], Path(file_path).stem)
        if progress_cb:
            progress_cb("Extracting", 55.0)
        return ExtractedDocumentResult(
            page_count=len(pages),
            ocr_pages_count=0,
            total_ocr_time_ms=0.0,
            metadata={"title": Path(file_path).stem, "format": "txt", "page_count": len(pages)},
            pages=pages,
        )

    def _extract_csv(
        self,
        file_path: str,
        progress_cb: Optional[Callable[[str, float], None]] = None,
    ) -> ExtractedDocumentResult:
        raw = Path(file_path).read_text(encoding="utf-8", errors="replace")
        reader = list(csv.reader(io.StringIO(raw)))
        if not reader:
            raise ValueError("CSV file is empty.")
        headers = reader[0]
        rows = reader[1:]
        batch_size = 40
        pages: List[ExtractedPageData] = []
        if not rows:
            rows = [headers]
        for idx in range(0, max(1, len(rows)), batch_size):
            batch = rows[idx: idx + batch_size]
            page_num = (idx // batch_size) + 1
            tbl = {
                "table_index": 1,
                "headers": headers,
                "rows": batch,
                "row_count": len(batch),
            }
            lines = [f"Row {idx + r_i + 1}: " + ", ".join(f"{h}={v}" for h, v in zip(headers, row)) for r_i, row in enumerate(batch)]
            text_content = "\n".join(lines)
            pages.append(
                ExtractedPageData(
                    page_number=page_num,
                    section_title=f"CSV Rows {idx + 1}-{idx + len(batch)}",
                    raw_text=text_content,
                    ocr_text="",
                    text_content=text_content,
                    tables_json=[tbl],
                    entities_json=_extract_quick_entities(text_content),
                    page_hash=_normalize_page_hash(text_content),
                )
            )
        if progress_cb:
            progress_cb("Extracting", 55.0)
        return ExtractedDocumentResult(
            page_count=len(pages),
            ocr_pages_count=0,
            total_ocr_time_ms=0.0,
            metadata={"title": Path(file_path).stem, "format": "csv", "rows": len(rows), "page_count": len(pages)},
            pages=pages,
        )

    def _chunk_text_into_virtual_pages(
        self,
        full_text: str,
        tables: List[Dict[str, Any]],
        default_title: str,
        chars_per_page: int = 2400,
    ) -> List[ExtractedPageData]:
        paragraphs = [p.strip() for p in re.split(r"\n{2,}|\f", full_text) if p.strip()]
        pages: List[ExtractedPageData] = []
        buf: List[str] = []
        buf_len = 0
        page_num = 1
        prev_heading = default_title

        for para in paragraphs:
            if buf_len + len(para) > chars_per_page and buf:
                chunk_text = "\n\n".join(buf)
                prev_heading = _detect_section_heading(chunk_text, prev_heading)
                pages.append(
                    ExtractedPageData(
                        page_number=page_num,
                        section_title=prev_heading,
                        raw_text=chunk_text,
                        ocr_text="",
                        text_content=chunk_text,
                        tables_json=tables if page_num == 1 else [],
                        entities_json=_extract_quick_entities(chunk_text),
                        page_hash=_normalize_page_hash(chunk_text),
                    )
                )
                page_num += 1
                buf = [para]
                buf_len = len(para)
            else:
                buf.append(para)
                buf_len += len(para)

        if buf:
            chunk_text = "\n\n".join(buf)
            prev_heading = _detect_section_heading(chunk_text, prev_heading)
            pages.append(
                ExtractedPageData(
                    page_number=page_num,
                    section_title=prev_heading,
                    raw_text=chunk_text,
                    ocr_text="",
                    text_content=chunk_text,
                    tables_json=tables if page_num == 1 else [],
                    entities_json=_extract_quick_entities(chunk_text),
                    page_hash=_normalize_page_hash(chunk_text),
                )
            )
        return pages


document_extractor = DocumentExtractor()
