import pickle
import re
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from rank_bm25 import BM25Okapi
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.models import Document, DocumentPage
from app.services.embeddings.embedder import embedding_service

try:
    import faiss as _faiss
    HAS_FAISS = True
except Exception:
    _faiss = None
    HAS_FAISS = False

TOKEN_RE = re.compile(r"[a-zA-Z0-9₹$€£.%_-]+")


def tokenize(text: str) -> List[str]:
    return [t.lower() for t in TOKEN_RE.findall(text or "") if len(t) > 1]


def extract_snippet_and_highlights(text: str, query: str, max_len: int = 420) -> Tuple[str, List[str]]:
    if not text:
        return "", []
    q_terms = [t for t in tokenize(query) if len(t) > 2]
    lower = text.lower()

    idx = lower.find(query.lower()) if len(query) >= 4 else -1
    if idx == -1 and q_terms:
        best_pos = 0
        best_hits = -1
        step = 120
        for pos in range(0, max(1, len(text) - max_len + 1), step):
            window = lower[pos: pos + max_len]
            hits = sum(1 for t in q_terms if t in window)
            if hits > best_hits:
                best_hits = hits
                best_pos = pos
        idx = best_pos
    elif idx == -1:
        idx = 0

    start = max(0, idx - 80)
    if start > 0:
        space_pos = text.find(" ", start)
        if space_pos != -1 and space_pos - start < 40:
            start = space_pos + 1
    end = min(len(text), start + max_len)
    snippet = text[start:end].strip()
    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."

    highlights: List[str] = []
    for term in q_terms:
        for m in re.finditer(re.escape(term), snippet, re.IGNORECASE):
            highlights.append(m.group(0))
    highlights = list(dict.fromkeys(highlights))[:12]
    return snippet, highlights


class CollectionSearchIndex:
    """In-memory + disk-persisted BM25 + FAISS/NumPy vector index for a collection."""

    def __init__(self, collection_id: str):
        self.collection_id = collection_id
        self.chunks: List[Dict[str, Any]] = []
        self.bm25: Optional[BM25Okapi] = None
        self.faiss_index: Optional[Any] = None
        self.vectors: Optional[np.ndarray] = None

    def build(self, chunks: List[Dict[str, Any]]) -> None:
        self.chunks = chunks
        if not chunks:
            self.bm25 = None
            self.faiss_index = None
            self.vectors = None
            return

        tokenized_corpus = [tokenize(c["text"]) for c in chunks]
        self.bm25 = BM25Okapi(tokenized_corpus)

        texts = [c["text"] for c in chunks]
        vecs = embedding_service.embed_texts(texts, use_cache=True)
        self.vectors = vecs
        if HAS_FAISS and _faiss is not None:
            index = _faiss.IndexFlatIP(vecs.shape[1])
            index.add(vecs)
            self.faiss_index = index
        else:
            self.faiss_index = None

    def score_vectors(self, q_vec: np.ndarray) -> np.ndarray:
        if self.faiss_index is not None and _faiss is not None:
            n_fetch = len(self.chunks)
            dists, indices = self.faiss_index.search(q_vec, n_fetch)
            sem_scores = np.zeros(len(self.chunks), dtype=np.float32)
            for sc, chunk_idx in zip(dists[0], indices[0]):
                if 0 <= chunk_idx < len(self.chunks):
                    sem_scores[chunk_idx] = float(max(0.0, sc))
            return sem_scores
        if self.vectors is not None and len(self.chunks) > 0:
            sims = (self.vectors @ q_vec[0]).astype(np.float32)
            return np.maximum(0.0, sims)
        return np.zeros(len(self.chunks), dtype=np.float32)


class HybridSearchService:
    """Manages page/passage-level BM25 + Vector retrieval with Reciprocal Rank Fusion."""

    def __init__(self):
        self._lock = threading.RLock()
        self._cache: Dict[str, CollectionSearchIndex] = {}

    def _index_dir(self, collection_id: str) -> Path:
        p = settings.processed_path / "indexes" / collection_id
        p.mkdir(parents=True, exist_ok=True)
        return p

    def invalidate(self, collection_id: str) -> None:
        with self._lock:
            self._cache.pop(collection_id, None)
            for fname in ("meta.pkl", "vectors.npy", "vectors.faiss"):
                f = self._index_dir(collection_id) / fname
                if f.exists():
                    f.unlink()

    def build_collection_index(self, db: Session, collection_id: str) -> CollectionSearchIndex:
        rows = (
            db.query(DocumentPage, Document)
            .join(Document, DocumentPage.document_id == Document.id)
            .filter(Document.collection_id == collection_id)
            .filter(Document.status != "Failed")
            .order_by(Document.created_at, DocumentPage.page_number)
            .all()
        )

        chunks: List[Dict[str, Any]] = []
        for page, doc in rows:
            txt = (page.text_content or "").strip()
            if not txt:
                continue
            if len(txt) <= 1800:
                chunks.append({
                    "document_id": doc.id,
                    "document_name": doc.original_filename,
                    "page_number": page.page_number,
                    "section_title": page.section_title or "",
                    "text": txt,
                    "used_ocr": bool(page.used_ocr),
                    "dates": (page.entities_json or {}).get("dates", []),
                })
            else:
                step = 1300
                for offset in range(0, len(txt), step):
                    part = txt[offset: offset + 1600].strip()
                    if len(part) < 40 and offset > 0:
                        continue
                    chunks.append({
                        "document_id": doc.id,
                        "document_name": doc.original_filename,
                        "page_number": page.page_number,
                        "section_title": page.section_title or "",
                        "text": part,
                        "used_ocr": bool(page.used_ocr),
                        "dates": (page.entities_json or {}).get("dates", []),
                    })

        idx = CollectionSearchIndex(collection_id)
        idx.build(chunks)

        with self._lock:
            self._cache[collection_id] = idx
            try:
                idx_dir = self._index_dir(collection_id)
                with open(idx_dir / "meta.pkl", "wb") as f:
                    pickle.dump({"chunks": chunks, "bm25": idx.bm25}, f)
                if idx.vectors is not None:
                    np.save(idx_dir / "vectors.npy", idx.vectors)
                if idx.faiss_index is not None and HAS_FAISS and _faiss is not None:
                    _faiss.write_index(idx.faiss_index, str(idx_dir / "vectors.faiss"))
            except Exception:
                pass
        return idx

    def _get_or_load_index(self, db: Session, collection_id: str) -> CollectionSearchIndex:
        with self._lock:
            if collection_id in self._cache:
                return self._cache[collection_id]
            idx_dir = self._index_dir(collection_id)
            meta_file = idx_dir / "meta.pkl"
            vec_file = idx_dir / "vectors.npy"
            faiss_file = idx_dir / "vectors.faiss"
            if meta_file.exists() and vec_file.exists():
                try:
                    with open(meta_file, "rb") as f:
                        data = pickle.load(f)
                    idx = CollectionSearchIndex(collection_id)
                    idx.chunks = data["chunks"]
                    idx.bm25 = data["bm25"]
                    idx.vectors = np.load(vec_file)
                    if HAS_FAISS and _faiss is not None and faiss_file.exists():
                        idx.faiss_index = _faiss.read_index(str(faiss_file))
                    self._cache[collection_id] = idx
                    return idx
                except Exception:
                    pass
        return self.build_collection_index(db, collection_id)

    def search(
        self,
        db: Session,
        query: str,
        collection_id: Optional[str] = None,
        mode: str = "hybrid",
        document_id: Optional[str] = None,
        page_number: Optional[int] = None,
        date_filter: Optional[str] = None,
        top_k: int = 8,
        exact_phrase: bool = False,
    ) -> Tuple[List[Dict[str, Any]], float]:
        t0 = time.perf_counter()

        if collection_id:
            collection_ids = [collection_id]
        else:
            collection_ids = [r[0] for r in db.query(Document.collection_id).distinct().all()]

        all_candidates: List[Dict[str, Any]] = []
        q_tokens = tokenize(query)
        q_vec = embedding_service.embed_texts([query], use_cache=False)
        k_rrf = settings.HYBRID_RRF_K

        for cid in collection_ids:
            idx = self._get_or_load_index(db, cid)
            if not idx.chunks or idx.bm25 is None:
                continue

            eligible_mask = []
            for i, c in enumerate(idx.chunks):
                if document_id and c["document_id"] != document_id:
                    continue
                if page_number is not None and c["page_number"] != page_number:
                    continue
                if date_filter and date_filter.lower() not in c["text"].lower():
                    continue
                if exact_phrase and query.lower() not in c["text"].lower():
                    continue
                eligible_mask.append(i)

            if not eligible_mask:
                continue

            bm25_scores = idx.bm25.get_scores(q_tokens) if q_tokens else np.zeros(len(idx.chunks))
            sem_scores = idx.score_vectors(q_vec)

            eligible_bm25 = sorted(eligible_mask, key=lambda i: bm25_scores[i], reverse=True)
            eligible_sem = sorted(eligible_mask, key=lambda i: sem_scores[i], reverse=True)
            bm25_rank_map = {ci: r + 1 for r, ci in enumerate(eligible_bm25)}
            sem_rank_map = {ci: r + 1 for r, ci in enumerate(eligible_sem)}
            max_bm25 = max([float(bm25_scores[i]) for i in eligible_mask] + [1e-6])

            for ci in eligible_mask:
                c = idx.chunks[ci]
                b_raw = float(bm25_scores[ci])
                b_norm = b_raw / max_bm25 if max_bm25 > 0 else 0.0
                s_score = float(sem_scores[ci])
                b_rank = bm25_rank_map[ci]
                s_rank = sem_rank_map[ci]

                reasons: List[str] = []
                phrase_match = query.lower() in c["text"].lower()
                if phrase_match:
                    reasons.append("Exact phrase match")

                if mode == "keyword":
                    score = b_norm + (0.35 if phrase_match else 0.0)
                    if b_raw > 0:
                        reasons.append(f"BM25 rank #{b_rank}")
                elif mode == "semantic":
                    score = s_score
                    reasons.append(f"Vector similarity rank #{s_rank}")
                else:
                    rrf = (1.0 / (k_rrf + b_rank)) + (1.0 / (k_rrf + s_rank))
                    lexical_bonus = 0.008 * b_norm + (0.015 if phrase_match else 0.0)
                    score = rrf + lexical_bonus
                    if b_raw > 0:
                        reasons.append(f"BM25 rank #{b_rank}")
                    reasons.append(f"Semantic rank #{s_rank}")

                if mode == "keyword" and b_raw <= 0 and not phrase_match:
                    continue

                snippet, highlights = extract_snippet_and_highlights(c["text"], query)
                all_candidates.append({
                    "document_id": c["document_id"],
                    "document_name": c["document_name"],
                    "page_number": c["page_number"],
                    "section_title": c["section_title"],
                    "passage": snippet,
                    "full_text": c["text"],
                    "highlights": highlights,
                    "hybrid_score": round(float(score), 5),
                    "keyword_score": round(float(b_norm), 4),
                    "semantic_score": round(float(s_score), 4),
                    "keyword_rank": b_rank,
                    "semantic_rank": s_rank,
                    "match_reasons": reasons,
                    "used_ocr": c["used_ocr"],
                })

        dedup: Dict[Tuple[str, int], Dict[str, Any]] = {}
        for item in sorted(all_candidates, key=lambda x: x["hybrid_score"], reverse=True):
            key = (item["document_id"], item["page_number"])
            if key not in dedup:
                dedup[key] = item

        results = list(dedup.values())[:top_k]
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return results, round(elapsed_ms, 2)


hybrid_search_service = HybridSearchService()
