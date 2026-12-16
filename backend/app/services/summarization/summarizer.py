import re
import time
from collections import defaultdict
from typing import Any, Dict, List, Tuple
from sqlalchemy.orm import Session

from app.models.models import (
    Contradiction,
    Document,
    DocumentPage,
    ExtractedFact,
    SummaryRecord,
)
from app.services.llm.gateway import llm_gateway

SUMMARY_VIEW_TITLES = {
    "executive": "Executive Summary",
    "detailed": "Detailed Summary",
    "document_wise": "Document-wise Summary",
    "key_facts": "Key Facts and Figures",
    "dates_deadlines": "Important Dates and Deadlines",
    "exceptions_conditions": "Exceptions and Conditions",
    "risks_obligations": "Risks and Obligations",
    "conflicting_info": "Conflicting Information",
    "unanswered_questions": "Unanswered Questions",
}


def _score_sentence(sent: str) -> float:
    score = 0.0
    if re.search(r"(?:₹|Rs\.?|INR|USD|\$|EUR|€|\d+%)", sent):
        score += 3.0
    if re.search(r"\b(?:20\d{2}|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|deadline|FY\d{4})\b", sent, re.I):
        score += 2.0
    if re.search(r"\b(?:shall|must|required|except|unless|provided that|subject to|risk|penalty|audit|finding|budget|allocated)\b", sent, re.I):
        score += 2.2
    if 45 <= len(sent) <= 280:
        score += 1.0
    return score


def summarize_page_text(text: str, max_sentences: int = 3) -> str:
    if not text.strip():
        return ""
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.strip()) >= 25]
    if not sents:
        return text.strip()[:260]
    ranked = sorted(enumerate(sents), key=lambda x: _score_sentence(x[1]), reverse=True)
    top_indices = sorted([idx for idx, _ in ranked[:max_sentences]])
    return " ".join(sents[i] for i in top_indices)


class HierarchicalSummarizer:
    """
    Map-reduce hierarchical summarizer:
      Stage 1 (Map): Page-level summaries preserving numbers, dates, obligations, exceptions.
      Stage 2 (Document Reduce): Document-level summaries across all pages of each document.
      Stage 3 (Collection Reduce): Nine comprehensive views with strict page citations.
    """

    def generate_collection_summaries(
        self,
        db: Session,
        collection_id: str,
        force_regenerate: bool = False,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()

        if not force_regenerate:
            existing = (
                db.query(SummaryRecord)
                .filter(SummaryRecord.collection_id == collection_id, SummaryRecord.document_id.is_(None))
                .all()
            )
            if len(existing) == len(SUMMARY_VIEW_TITLES):
                return self._format_existing(db, collection_id, existing)

        docs: List[Document] = (
            db.query(Document)
            .filter(Document.collection_id == collection_id, Document.status != "Failed")
            .order_by(Document.created_at)
            .all()
        )
        if not docs:
            return {"collection_id": collection_id, "views": {}, "document_summaries": [], "total_generation_time_ms": 0.0}

        # Clear prior summaries for this collection
        db.query(SummaryRecord).filter(SummaryRecord.collection_id == collection_id).delete()

        # Stage 1 & 2: Ensure page summaries exist & build document-level summaries
        doc_summaries: List[Dict[str, Any]] = []
        all_salient_claims: List[Dict[str, Any]] = []

        for doc in docs:
            pages: List[DocumentPage] = (
                db.query(DocumentPage)
                .filter(DocumentPage.document_id == doc.id)
                .order_by(DocumentPage.page_number)
                .all()
            )
            doc_claims: List[Dict[str, Any]] = []
            for p in pages:
                if not p.page_summary and p.text_content:
                    p.page_summary = summarize_page_text(p.text_content, max_sentences=2)
                if p.page_summary and not p.is_duplicate_page:
                    # Pick best sentence on page anchored to exact page number
                    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", p.page_summary) if len(s.strip()) >= 20]
                    for s in sents[:2]:
                        doc_claims.append({
                            "text": s,
                            "score": _score_sentence(s),
                            "citation": {
                                "document_id": doc.id,
                                "document_name": doc.original_filename,
                                "page_number": p.page_number,
                                "passage": s,
                            },
                        })

            # Deduplicate near-identical claims within document
            doc_claims_sorted = sorted(doc_claims, key=lambda c: c["score"], reverse=True)
            selected_doc_claims: List[Dict[str, Any]] = []
            seen_prefixes = set()
            for c in doc_claims_sorted:
                pref = re.sub(r"\W+", "", c["text"].lower())[:60]
                if pref not in seen_prefixes:
                    seen_prefixes.add(pref)
                    selected_doc_claims.append(c)
                if len(selected_doc_claims) >= 8:
                    break

            all_salient_claims.extend(selected_doc_claims)

            doc_summary_claims = [
                {
                    "text": c["text"],
                    "claim_type": "fact",
                    "category": "Document Finding",
                    "citations": [c["citation"]],
                }
                for c in selected_doc_claims[:6]
            ]
            doc_md = "\n".join(
                f"- {c['text']} [{c['citation']['document_name']}, Page {c['citation']['page_number']}]"
                for c in selected_doc_claims[:6]
            )
            doc_summaries.append({
                "document_id": doc.id,
                "document_name": doc.original_filename,
                "page_count": doc.page_count,
                "ocr_pages_count": doc.ocr_pages_count,
                "claims": doc_summary_claims,
                "markdown": doc_md,
            })

            db.add(
                SummaryRecord(
                    collection_id=collection_id,
                    document_id=doc.id,
                    summary_type="document_level",
                    content_json=doc_summary_claims,
                    markdown_content=doc_md,
                    generation_time_ms=0.0,
                    provider_used=llm_gateway.active_provider(),
                )
            )

        # Fetch all structured facts and detected contradictions
        facts: List[ExtractedFact] = (
            db.query(ExtractedFact)
            .filter(ExtractedFact.collection_id == collection_id)
            .order_by(ExtractedFact.confidence.desc())
            .all()
        )
        contradictions: List[Contradiction] = (
            db.query(Contradiction)
            .filter(Contradiction.collection_id == collection_id)
            .all()
        )

        # Stage 3: Build all 9 collection-level summary views
        provider = llm_gateway.active_provider()
        views_data = self._build_all_views(docs, doc_summaries, all_salient_claims, facts, contradictions, provider)

        total_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        for stype, v in views_data.items():
            db.add(
                SummaryRecord(
                    collection_id=collection_id,
                    document_id=None,
                    summary_type=stype,
                    content_json=v["claims"],
                    markdown_content=v["markdown_content"],
                    generation_time_ms=v["generation_time_ms"],
                    provider_used=v["provider_used"],
                )
            )
        db.commit()

        return {
            "collection_id": collection_id,
            "views": views_data,
            "document_summaries": doc_summaries,
            "total_generation_time_ms": total_ms,
        }

    def _build_all_views(
        self,
        docs: List[Document],
        doc_summaries: List[Dict[str, Any]],
        all_salient_claims: List[Dict[str, Any]],
        facts: List[ExtractedFact],
        contradictions: List[Contradiction],
        provider: str,
    ) -> Dict[str, Any]:
        views: Dict[str, Any] = {}
        total_pages = sum(d.page_count for d in docs)

        def fact_to_claim(f: ExtractedFact, claim_type: str = "fact", category: str = "") -> Dict[str, Any]:
            return {
                "text": f.source_passage,
                "claim_type": claim_type,
                "category": category or f.fact_type,
                "citations": [{
                    "document_id": f.document_id,
                    "document_name": f.document_name,
                    "page_number": f.page_number,
                    "passage": f.source_passage,
                }],
            }

        def dedup_claims(claims: List[Dict[str, Any]], limit: int = 25) -> List[Dict[str, Any]]:
            seen = set()
            out = []
            for c in claims:
                sig = re.sub(r"\W+", "", c["text"].lower())[:70]
                if sig not in seen:
                    seen.add(sig)
                    out.append(c)
                if len(out) >= limit:
                    break
            return out

        # 1. Executive Summary
        t_v = time.perf_counter()
        top_salient = sorted(all_salient_claims, key=lambda x: x["score"], reverse=True)
        exec_claims: List[Dict[str, Any]] = []
        # Ensure coverage across every document (at least 1 claim per doc, up to 12 total)
        by_doc = defaultdict(list)
        for c in top_salient:
            by_doc[c["citation"]["document_id"]].append(c)
        for doc in docs:
            if by_doc[doc.id]:
                c = by_doc[doc.id][0]
                exec_claims.append({
                    "text": c["text"],
                    "claim_type": "fact",
                    "category": f"Overview ({doc.original_filename})",
                    "citations": [c["citation"]],
                })
        for c in top_salient:
            if len(exec_claims) >= 12:
                break
            exec_claims.append({
                "text": c["text"],
                "claim_type": "fact",
                "category": "Key Synthesis",
                "citations": [c["citation"]],
            })
        exec_claims = dedup_claims(exec_claims, limit=12)

        # Optional LLM synthesis refinement over mapped evidence
        llm_exec = llm_gateway.generate_grounded_text(
            system_instruction=(
                "You are a precision document analyst. Write a concise executive summary using ONLY the provided "
                "<passage> evidence. Cite every factual sentence inline as [DocumentName, Page N]. "
                "Explicitly separate verified facts from interpretations. Never invent numbers or dates."
            ),
            user_prompt=f"Synthesize an executive summary covering {len(docs)} documents ({total_pages} pages).",
            passages=[c["citations"][0] | {"text": c["text"]} for c in exec_claims if c["citations"]],
        )
        exec_md = llm_exec if llm_exec else "\n".join(
            f"- {c['text']} ({c['citations'][0]['document_name']}, Page {c['citations'][0]['page_number']})"
            for c in exec_claims
        )
        views["executive"] = {
            "summary_type": "executive",
            "title": SUMMARY_VIEW_TITLES["executive"],
            "claims": exec_claims,
            "markdown_content": exec_md,
            "generation_time_ms": round((time.perf_counter() - t_v) * 1000.0, 2),
            "provider_used": provider if llm_exec else "local-synthesizer",
        }

        # 2. Detailed Summary
        t_v = time.perf_counter()
        detailed_claims = dedup_claims(
            [
                {
                    "text": c["text"],
                    "claim_type": "fact",
                    "category": c["citation"]["document_name"],
                    "citations": [c["citation"]],
                }
                for c in top_salient
            ],
            limit=30,
        )
        views["detailed"] = {
            "summary_type": "detailed",
            "title": SUMMARY_VIEW_TITLES["detailed"],
            "claims": detailed_claims,
            "markdown_content": "\n".join(
                f"- **{c['citations'][0]['document_name']} (p. {c['citations'][0]['page_number']})**: {c['text']}"
                for c in detailed_claims
            ),
            "generation_time_ms": round((time.perf_counter() - t_v) * 1000.0, 2),
            "provider_used": "local-synthesizer",
        }

        # 3. Document-wise Summary
        t_v = time.perf_counter()
        doc_wise_claims = []
        for ds in doc_summaries:
            for cl in ds["claims"][:4]:
                doc_wise_claims.append(cl)
        views["document_wise"] = {
            "summary_type": "document_wise",
            "title": SUMMARY_VIEW_TITLES["document_wise"],
            "claims": doc_wise_claims,
            "markdown_content": "\n\n".join(
                f"### {ds['document_name']} ({ds['page_count']} pages)\n{ds['markdown']}"
                for ds in doc_summaries
            ),
            "generation_time_ms": round((time.perf_counter() - t_v) * 1000.0, 2),
            "provider_used": "local-synthesizer",
        }

        # 4. Key Facts & Figures
        t_v = time.perf_counter()
        num_facts = [f for f in facts if f.fact_type in ("monetary", "percentage", "numerical_limit")]
        kf_claims = dedup_claims([fact_to_claim(f, "fact", f.fact_type) for f in num_facts], limit=30)
        views["key_facts"] = {
            "summary_type": "key_facts",
            "title": SUMMARY_VIEW_TITLES["key_facts"],
            "claims": kf_claims,
            "markdown_content": "\n".join(
                f"- **{c['category'].upper()}**: {c['text']} ({c['citations'][0]['document_name']}, Page {c['citations'][0]['page_number']})"
                for c in kf_claims
            ),
            "generation_time_ms": round((time.perf_counter() - t_v) * 1000.0, 2),
            "provider_used": "local-synthesizer",
        }

        # 5. Important Dates & Deadlines
        t_v = time.perf_counter()
        date_facts = [f for f in facts if f.fact_type == "date"]
        # Prioritize deadlines first
        date_facts.sort(key=lambda f: (0 if f.unit == "deadline" else 1, -f.confidence))
        dt_claims = dedup_claims([fact_to_claim(f, "fact", f.unit) for f in date_facts], limit=30)
        views["dates_deadlines"] = {
            "summary_type": "dates_deadlines",
            "title": SUMMARY_VIEW_TITLES["dates_deadlines"],
            "claims": dt_claims,
            "markdown_content": "\n".join(
                f"- **[{c['citations'][0]['document_name']}, p. {c['citations'][0]['page_number']}]** {c['text']}"
                for c in dt_claims
            ),
            "generation_time_ms": round((time.perf_counter() - t_v) * 1000.0, 2),
            "provider_used": "local-synthesizer",
        }

        # 6. Exceptions & Conditions
        t_v = time.perf_counter()
        exc_facts = [f for f in facts if f.fact_type in ("exception", "condition")]
        exc_claims = dedup_claims([fact_to_claim(f, "fact", f.fact_type) for f in exc_facts], limit=30)
        views["exceptions_conditions"] = {
            "summary_type": "exceptions_conditions",
            "title": SUMMARY_VIEW_TITLES["exceptions_conditions"],
            "claims": exc_claims,
            "markdown_content": "\n".join(
                f"- **[{c['category'].title()}]** {c['text']} ({c['citations'][0]['document_name']}, p. {c['citations'][0]['page_number']})"
                for c in exc_claims
            ),
            "generation_time_ms": round((time.perf_counter() - t_v) * 1000.0, 2),
            "provider_used": "local-synthesizer",
        }

        # 7. Risks & Obligations
        t_v = time.perf_counter()
        ob_facts = [f for f in facts if f.fact_type == "obligation"]
        ob_claims = dedup_claims([fact_to_claim(f, "fact", "obligation") for f in ob_facts], limit=30)
        views["risks_obligations"] = {
            "summary_type": "risks_obligations",
            "title": SUMMARY_VIEW_TITLES["risks_obligations"],
            "claims": ob_claims,
            "markdown_content": "\n".join(
                f"- {c['text']} ({c['citations'][0]['document_name']}, p. {c['citations'][0]['page_number']})"
                for c in ob_claims
            ),
            "generation_time_ms": round((time.perf_counter() - t_v) * 1000.0, 2),
            "provider_used": "local-synthesizer",
        }

        # 8. Conflicting Information
        t_v = time.perf_counter()
        conf_claims = []
        for c in contradictions[:25]:
            conf_claims.append({
                "text": f"{c.statement_summary} — {c.explanation}",
                "claim_type": "fact",
                "category": c.category,
                "citations": [
                    {
                        "document_id": c.doc_a_id,
                        "document_name": c.doc_a_name,
                        "page_number": c.doc_a_page,
                        "passage": c.doc_a_passage,
                    },
                    {
                        "document_id": c.doc_b_id,
                        "document_name": c.doc_b_name,
                        "page_number": c.doc_b_page,
                        "passage": c.doc_b_passage,
                    },
                ],
            })
        views["conflicting_info"] = {
            "summary_type": "conflicting_info",
            "title": SUMMARY_VIEW_TITLES["conflicting_info"],
            "claims": conf_claims,
            "markdown_content": "\n".join(
                f"- **[{c['category']}]** {c['text']}" for c in conf_claims
            ) if conf_claims else "No cross-document contradictions detected across analyzed documents.",
            "generation_time_ms": round((time.perf_counter() - t_v) * 1000.0, 2),
            "provider_used": "local-synthesizer",
        }

        # 9. Unanswered Questions / Information Gaps
        t_v = time.perf_counter()
        gap_claims: List[Dict[str, Any]] = []
        if contradictions:
            for c in contradictions[:5]:
                gap_claims.append({
                    "text": f"Resolution required for '{c.topic}': Which source governs between {c.doc_a_name} (p. {c.doc_a_page}: {c.doc_a_value}) and {c.doc_b_name} (p. {c.doc_b_page}: {c.doc_b_value})?",
                    "claim_type": "missing_info",
                    "category": "Ambiguity / Conflict",
                    "citations": [
                        {"document_id": c.doc_a_id, "document_name": c.doc_a_name, "page_number": c.doc_a_page, "passage": c.doc_a_passage},
                        {"document_id": c.doc_b_id, "document_name": c.doc_b_name, "page_number": c.doc_b_page, "passage": c.doc_b_passage},
                    ],
                })
        if not date_facts:
            gap_claims.append({
                "text": "Missing explicit effective dates or milestone deadlines across uploaded documents.",
                "claim_type": "missing_info",
                "category": "Missing Schedule Data",
                "citations": [],
            })
        if not exc_facts:
            gap_claims.append({
                "text": "No explicit exemption or waiver clauses identified; confirm whether silent clauses imply zero exceptions.",
                "claim_type": "assumption",
                "category": "Policy Coverage Gap",
                "citations": [],
            })
        if not gap_claims:
            gap_claims.append({
                "text": "All major structural fact categories (budgets, dates, obligations, exceptions) have at least partial documentary coverage; verify sign-off authority where not explicitly named.",
                "claim_type": "interpretation",
                "category": "Verification Note",
                "citations": [],
            })
        views["unanswered_questions"] = {
            "summary_type": "unanswered_questions",
            "title": SUMMARY_VIEW_TITLES["unanswered_questions"],
            "claims": gap_claims,
            "markdown_content": "\n".join(f"- **[{g['claim_type'].upper()}]** {g['text']}" for g in gap_claims),
            "generation_time_ms": round((time.perf_counter() - t_v) * 1000.0, 2),
            "provider_used": "local-synthesizer",
        }

        return views

    def _format_existing(self, db: Session, collection_id: str, records: List[SummaryRecord]) -> Dict[str, Any]:
        views: Dict[str, Any] = {}
        total_ms = 0.0
        for r in records:
            views[r.summary_type] = {
                "summary_type": r.summary_type,
                "title": SUMMARY_VIEW_TITLES.get(r.summary_type, r.summary_type),
                "claims": r.content_json or [],
                "markdown_content": r.markdown_content or "",
                "generation_time_ms": r.generation_time_ms or 0.0,
                "provider_used": r.provider_used or "local-synthesizer",
            }
            total_ms += r.generation_time_ms or 0.0

        doc_recs = (
            db.query(SummaryRecord, Document)
            .join(Document, SummaryRecord.document_id == Document.id)
            .filter(SummaryRecord.collection_id == collection_id, SummaryRecord.summary_type == "document_level")
            .all()
        )
        doc_summaries = [
            {
                "document_id": doc.id,
                "document_name": doc.original_filename,
                "page_count": doc.page_count,
                "ocr_pages_count": doc.ocr_pages_count,
                "claims": rec.content_json or [],
                "markdown": rec.markdown_content or "",
            }
            for rec, doc in doc_recs
        ]
        return {
            "collection_id": collection_id,
            "views": views,
            "document_summaries": doc_summaries,
            "total_generation_time_ms": round(total_ms, 2),
        }


hierarchical_summarizer = HierarchicalSummarizer()
