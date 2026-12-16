import re
import time
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.models import (
    ChatMessage,
    ChatSession,
    Contradiction,
    Document,
    ExtractedFact,
)
from app.services.llm.gateway import llm_gateway
from app.services.retrieval.hybrid_search import hybrid_search_service, tokenize

INSUFFICIENT_EVIDENCE_MSG = "Insufficient evidence found in the uploaded documents."


class QuestionAnsweringService:
    """
    Evidence-grounded QA service with hybrid retrieval, follow-up context resolution,
    strict citation provenance, and explicit insufficient-evidence handling.
    """

    def ask(
        self,
        db: Session,
        collection_id: str,
        question: str,
        session_id: Optional[str] = None,
        top_k: int = 8,
        target_seconds: Optional[float] = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        target_s = target_seconds or settings.QA_RESPONSE_TIME_TARGET_SECONDS

        if session_id:
            session = db.query(ChatSession).filter(ChatSession.id == session_id).first()
            if not session:
                session = ChatSession(id=session_id, collection_id=collection_id, title=question[:80])
                db.add(session)
                db.commit()
        else:
            session = ChatSession(collection_id=collection_id, title=question[:80])
            db.add(session)
            db.commit()

        # Resolve follow-up context using previous user turn if question contains pronouns/references
        history = (
            db.query(ChatMessage)
            .filter(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.created_at.desc())
            .limit(4)
            .all()
        )
        effective_query = question
        if history and len(question.split()) <= 10 and re.search(r"\b(it|they|them|those|that|these|same|more|above|earlier)\b", question, re.I):
            prev_user = next((m.content for m in history if m.role == "user"), "")
            if prev_user:
                effective_query = f"{prev_user} {question}"

        # Save user message
        user_msg = ChatMessage(
            session_id=session.id,
            collection_id=collection_id,
            role="user",
            content=question,
        )
        db.add(user_msg)
        db.commit()

        # Check collection has completed documents
        doc_count = (
            db.query(Document)
            .filter(Document.collection_id == collection_id, Document.status != "Failed")
            .count()
        )
        if doc_count == 0:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return self._persist_insufficient(db, session.id, collection_id, question, [], elapsed_ms, 0.0, target_s)

        # Hybrid retrieval
        passages, retrieval_ms = hybrid_search_service.search(
            db=db,
            query=effective_query,
            collection_id=collection_id,
            mode="hybrid",
            top_k=top_k,
        )

        # Verify actual lexical/semantic relevance so ungrounded questions return Insufficient evidence
        q_stop = {"what", "which", "where", "when", "whom", "whose", "does", "have", "with", "that", "this", "from", "about", "there", "between", "mentioned"}
        q_tokens = set(t for t in tokenize(effective_query) if len(t) > 2 and t not in q_stop)
        best_kw = max((p["keyword_score"] for p in passages), default=0.0)
        best_sem = max((p["semantic_score"] for p in passages), default=0.0)
        token_hits = 0
        for p in passages[:3]:
            ptoks = set(tokenize(p.get("full_text", p["passage"])))
            token_hits = max(token_hits, len(q_tokens & ptoks))

        # Specialized intents: contradictions / deadlines / numerical / exceptions
        q_low = question.lower()
        wants_contradictions = any(w in q_low for w in ("contradict", "conflict", "inconsisten", "discrepanc", "differ"))
        wants_deadlines = any(w in q_low for w in ("deadline", "due date", "timeline", "schedule", "milestone", "when"))
        wants_numbers = any(w in q_low for w in ("budget", "expenditure", "amount", "cost", "total", "numeric", "figure", "crore", "lakh", "dollar", "how much"))
        wants_exceptions = any(w in q_low for w in ("exception", "exempt", "waiver", "unless", "condition", "excluding"))

        special_evidence_found = False
        structured_bullets: List[str] = []
        citations: List[Dict[str, Any]] = []

        if wants_contradictions:
            contras = db.query(Contradiction).filter(Contradiction.collection_id == collection_id).all()
            if contras:
                special_evidence_found = True
                for c in contras[:6]:
                    structured_bullets.append(
                        f"- **[{c.category}] {c.topic}**: {c.doc_a_name} (Page {c.doc_a_page}) states `{c.doc_a_value}`, "
                        f"whereas {c.doc_b_name} (Page {c.doc_b_page}) states `{c.doc_b_value}`."
                    )
                    citations.append({
                        "document_id": c.doc_a_id,
                        "document_name": c.doc_a_name,
                        "page_number": c.doc_a_page,
                        "passage": c.doc_a_passage,
                    })
                    citations.append({
                        "document_id": c.doc_b_id,
                        "document_name": c.doc_b_name,
                        "page_number": c.doc_b_page,
                        "passage": c.doc_b_passage,
                    })

        if wants_deadlines:
            dfacts = (
                db.query(ExtractedFact)
                .filter(ExtractedFact.collection_id == collection_id, ExtractedFact.fact_type == "date")
                .limit(12)
                .all()
            )
            if dfacts:
                special_evidence_found = True
                for f in dfacts[:8]:
                    structured_bullets.append(
                        f"- **{f.value_text}** ({f.unit}): {f.source_passage} [{f.document_name}, Page {f.page_number}]"
                    )
                    citations.append({
                        "document_id": f.document_id,
                        "document_name": f.document_name,
                        "page_number": f.page_number,
                        "passage": f.source_passage,
                    })

        if wants_numbers:
            nfacts = (
                db.query(ExtractedFact)
                .filter(
                    ExtractedFact.collection_id == collection_id,
                    ExtractedFact.fact_type.in_(["monetary", "percentage", "numerical_limit"]),
                )
                .limit(14)
                .all()
            )
            if nfacts:
                special_evidence_found = True
                for f in nfacts[:8]:
                    structured_bullets.append(
                        f"- **{f.value_text}**: {f.source_passage} [{f.document_name}, Page {f.page_number}]"
                    )
                    citations.append({
                        "document_id": f.document_id,
                        "document_name": f.document_name,
                        "page_number": f.page_number,
                        "passage": f.source_passage,
                    })

        if wants_exceptions:
            efacts = (
                db.query(ExtractedFact)
                .filter(
                    ExtractedFact.collection_id == collection_id,
                    ExtractedFact.fact_type.in_(["exception", "condition"]),
                )
                .limit(12)
                .all()
            )
            if efacts:
                special_evidence_found = True
                for f in efacts[:8]:
                    structured_bullets.append(
                        f"- **[{f.fact_type.title()}]**: {f.source_passage} [{f.document_name}, Page {f.page_number}]"
                    )
                    citations.append({
                        "document_id": f.document_id,
                        "document_name": f.document_name,
                        "page_number": f.page_number,
                        "passage": f.source_passage,
                    })

        # Evidence sufficiency gate
        has_enough_evidence = special_evidence_found or (
            len(passages) > 0 and ((token_hits >= 1 and (best_kw >= 0.08 or best_sem >= 0.15)) or best_sem >= 0.45)
        )
        if not has_enough_evidence:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return self._persist_insufficient(db, session.id, collection_id, question, passages, elapsed_ms, retrieval_ms, target_s)

        # Build retrieved citations
        for p in passages[:5]:
            citations.append({
                "document_id": p["document_id"],
                "document_name": p["document_name"],
                "page_number": p["page_number"],
                "passage": p["passage"],
                "score": p["hybrid_score"],
            })

        # Deduplicate citations by (doc_id, page_number)
        dedup_cites: List[Dict[str, Any]] = []
        seen_c = set()
        for c in citations:
            k = (c["document_id"], c["page_number"])
            if k not in seen_c:
                seen_c.add(k)
                dedup_cites.append(c)

        # Try configured LLM first
        llm_input_passages = [
            {
                "document_name": p["document_name"],
                "page_number": p["page_number"],
                "text": p.get("full_text", p["passage"]),
            }
            for p in passages[:6]
        ]
        llm_answer = llm_gateway.generate_grounded_text(
            system_instruction=(
                "You are an evidence-grounded Document Intelligence Assistant. "
                "Answer ONLY using the facts inside <passage> tags. "
                "Every factual claim MUST include an inline citation [DocumentName, Page N]. "
                "If the evidence does not answer part of the question, state that clearly and never fabricate."
            ),
            user_prompt=question,
            passages=llm_input_passages,
        )

        provider_used = llm_gateway.active_provider() if llm_answer else "local-synthesizer"
        if llm_answer:
            answer_text = llm_answer
        else:
            answer_text = self._synthesize_extractive_answer(question, passages, structured_bullets)

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        clean_passages = [{k: v for k, v in p.items() if k != "full_text"} for p in passages]

        asst_msg = ChatMessage(
            session_id=session.id,
            collection_id=collection_id,
            role="assistant",
            content=answer_text,
            citations_json=dedup_cites,
            evidence_passages_json=clean_passages,
            response_time_ms=elapsed_ms,
            retrieval_time_ms=retrieval_ms,
            insufficient_evidence=False,
        )
        db.add(asst_msg)
        db.commit()

        return {
            "session_id": session.id,
            "message_id": asst_msg.id,
            "question": question,
            "answer": answer_text,
            "citations": dedup_cites,
            "evidence_passages": clean_passages,
            "response_time_ms": elapsed_ms,
            "retrieval_time_ms": retrieval_ms,
            "target_seconds": target_s,
            "within_target": (elapsed_ms / 1000.0) <= target_s,
            "insufficient_evidence": False,
            "provider_used": provider_used,
        }

    def _synthesize_extractive_answer(
        self,
        question: str,
        passages: List[Dict[str, Any]],
        structured_bullets: List[str],
    ) -> str:
        q_tokens = set(t for t in tokenize(question) if len(t) > 2)
        lines: List[str] = ["Based on the retrieved source evidence across the uploaded collection:\n"]

        if structured_bullets:
            lines.append("**Key Structured Findings:**")
            lines.extend(structured_bullets[:6])
            lines.append("")

        # Extract highest-scoring grounded sentences from top retrieved passages
        lines.append("**Supporting Source Evidence:**")
        seen_sents = set()
        added = 0
        for p in passages[:6]:
            full = p.get("full_text", p["passage"])
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", full) if len(s.strip()) >= 20]
            scored = sorted(
                sents,
                key=lambda s: (len(q_tokens & set(tokenize(s))), len(s) < 280),
                reverse=True,
            )
            for s in scored[:2]:
                sig = re.sub(r"\W+", "", s.lower())[:55]
                if sig in seen_sents:
                    continue
                seen_sents.add(sig)
                lines.append(f"- {s} [{p['document_name']}, Page {p['page_number']}]")
                added += 1
                if added >= 6:
                    break
            if added >= 6:
                break

        return "\n".join(lines).strip()

    def _persist_insufficient(
        self,
        db: Session,
        session_id: str,
        collection_id: str,
        question: str,
        passages: List[Dict[str, Any]],
        elapsed_ms: float,
        retrieval_ms: float,
        target_s: float,
    ) -> Dict[str, Any]:
        clean_passages = [{k: v for k, v in p.items() if k != "full_text"} for p in passages]
        msg = ChatMessage(
            session_id=session_id,
            collection_id=collection_id,
            role="assistant",
            content=INSUFFICIENT_EVIDENCE_MSG,
            citations_json=[],
            evidence_passages_json=clean_passages,
            response_time_ms=elapsed_ms,
            retrieval_time_ms=retrieval_ms,
            insufficient_evidence=True,
        )
        db.add(msg)
        db.commit()
        return {
            "session_id": session_id,
            "message_id": msg.id,
            "question": question,
            "answer": INSUFFICIENT_EVIDENCE_MSG,
            "citations": [],
            "evidence_passages": clean_passages,
            "response_time_ms": elapsed_ms,
            "retrieval_time_ms": retrieval_ms,
            "target_seconds": target_s,
            "within_target": (elapsed_ms / 1000.0) <= target_s,
            "insufficient_evidence": True,
            "provider_used": "local-synthesizer",
        }


qa_service = QuestionAnsweringService()
