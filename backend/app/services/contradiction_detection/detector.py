from collections import defaultdict
import re
from typing import Dict, List, Set, Tuple
from sqlalchemy.orm import Session

from app.models.models import Contradiction, ExtractedFact

ALIGNMENT_STOP = {
    "the", "and", "for", "with", "that", "this", "from", "was", "were", "are", "has",
    "have", "will", "shall", "must", "document", "report", "page", "section", "clause",
    "dated", "per", "under", "total", "project", "program", "year", "fiscal", "amount",
    "date", "deadline", "budget", "limit", "maximum", "minimum",
}

NEGATION_WORDS = {"not", "never", "no", "prohibited", "forbidden", "exempt", "excluded", "waived", "cannot", "may not"}
AFFIRM_WORDS = {"shall", "must", "required", "mandatory", "obligated", "compulsory", "enforced"}
SCOPE_ID_RE = re.compile(r"\b(?:zone\s+\d+|batch\s*#\d+|aud-\d+-\d+|clause\s+\d+(?:\.\d+)?|item\s+[a-z0-9]+|tx-\d+)\b", re.IGNORECASE)


def _content_tokens(text: str) -> Set[str]:
    words = re.findall(r"[a-zA-Z]{3,}", text.lower())
    return {w for w in words if w not in ALIGNMENT_STOP}


def _jaccard(a: Set[str], b: Set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


class ContradictionDetector:
    """
    Cross-document fact comparison and discrepancy classifier.
    Uses an inverted token index for fast candidate generation on 1,000+ page collections,
    guards against false positives from distinct reporting periods, and classifies discrepancies.
    """

    def detect_for_collection(self, db: Session, collection_id: str) -> List[Contradiction]:
        existing_reviews: Dict[Tuple[str, str, str], Tuple[str, str]] = {}
        for old in db.query(Contradiction).filter(Contradiction.collection_id == collection_id).all():
            if old.review_status != "Needs Review":
                key = (old.doc_a_id, old.doc_b_id, old.topic)
                existing_reviews[key] = (old.review_status, old.review_notes)

        db.query(Contradiction).filter(Contradiction.collection_id == collection_id).delete()

        facts: List[ExtractedFact] = (
            db.query(ExtractedFact)
            .filter(ExtractedFact.collection_id == collection_id)
            .filter(ExtractedFact.fact_type.in_(["monetary", "percentage", "date", "numerical_limit", "obligation", "exception"]))
            .all()
        )

        if len(facts) < 2:
            db.commit()
            return []

        token_list: List[Set[str]] = [
            _content_tokens(f"{f.subject} {f.metric_key.replace('_', ' ')} {f.source_passage}")
            for f in facts
        ]
        year_list: List[Set[str]] = [set(re.findall(r"(?<!\d)(20\d{2})(?!\d)", f.document_name)) for f in facts]
        scope_list: List[Set[str]] = [set(m.lower() for m in SCOPE_ID_RE.findall(f.source_passage)) for f in facts]

        # Build inverted index ignoring overly frequent boilerplate tokens (>12% of facts when corpus is large)
        inverted: Dict[str, List[int]] = defaultdict(list)
        for idx, toks in enumerate(token_list):
            for t in toks:
                inverted[t].append(idx)
        max_df = max(25, int(len(facts) * 0.12)) if len(facts) > 100 else len(facts) + 1

        # Deduplicate repeated identical claims per document before pairing
        rep_facts: List[int] = []
        seen_doc_fact: Set[Tuple[str, str, str]] = set()
        for idx, f in enumerate(facts):
            sig = (f.document_id, f.fact_type, f.value_text)
            if sig not in seen_doc_fact:
                seen_doc_fact.add(sig)
                rep_facts.append(idx)

        findings: List[Contradiction] = []
        seen_pairs: Set[Tuple[str, int, str, int, str]] = set()
        checked_idx_pairs: Set[Tuple[int, int]] = set()

        for i in rep_facts:
            fa = facts[i]
            ta = token_list[i]
            ya = year_list[i]

            # Gather candidate indices sharing >= 2 non-boilerplate tokens
            cand_counts: Dict[int, int] = defaultdict(int)
            for t in ta:
                postings = inverted.get(t, [])
                if len(postings) > max_df:
                    continue
                for j in postings:
                    if j != i:
                        cand_counts[j] += 1

            # Sort candidates by shared token overlap and evaluate top 40 per fact
            top_cands = sorted((j for j, cnt in cand_counts.items() if cnt >= 2), key=lambda j: cand_counts[j], reverse=True)[:40]
            for j in top_cands:
                pair_idx = (min(i, j), max(i, j))
                if pair_idx in checked_idx_pairs:
                    continue
                checked_idx_pairs.add(pair_idx)

                fb = facts[j]
                if fa.document_id == fb.document_id:
                    continue

                # Context & reporting-period guard
                if fa.context_period and fb.context_period and fa.context_period != fb.context_period:
                    continue
                sa, sb = scope_list[i], scope_list[j]
                if sa and sb and sa != sb:
                    continue
                yb = year_list[j]
                if ya and yb and ya != yb:
                    continue
                if (fa.context_period and yb and not any(y in fa.context_period for y in yb)) or (
                    fb.context_period and ya and not any(y in fb.context_period for y in ya)
                ):
                    continue

                tb = token_list[j]
                sim = _jaccard(ta, tb)
                if sim < 0.26:
                    continue

                finding = self._evaluate_pair(fa, fb, sim)
                if finding is None:
                    continue

                cat, sev, topic, summary, explanation = finding
                pair_sig = tuple(sorted([
                    (fa.document_id, fa.page_number, fa.value_text),
                    (fb.document_id, fb.page_number, fb.value_text),
                ]))
                dedup_key = (pair_sig[0][0], pair_sig[0][1], pair_sig[1][0], pair_sig[1][1], cat)
                if dedup_key in seen_pairs:
                    continue
                seen_pairs.add(dedup_key)

                rev_status, rev_notes = existing_reviews.get((fa.document_id, fb.document_id, topic), ("Needs Review", ""))
                c = Contradiction(
                    collection_id=collection_id,
                    category=cat,
                    severity=sev,
                    topic=topic[:250],
                    statement_summary=summary,
                    explanation=explanation,
                    doc_a_id=fa.document_id,
                    doc_a_name=fa.document_name,
                    doc_a_page=fa.page_number,
                    doc_a_value=fa.value_text,
                    doc_a_passage=fa.source_passage,
                    doc_b_id=fb.document_id,
                    doc_b_name=fb.document_name,
                    doc_b_page=fb.page_number,
                    doc_b_value=fb.value_text,
                    doc_b_passage=fb.source_passage,
                    review_status=rev_status,
                    review_notes=rev_notes,
                )
                db.add(c)
                findings.append(c)

        db.commit()
        return findings

    def _evaluate_pair(
        self,
        fa: ExtractedFact,
        fb: ExtractedFact,
        sim: float,
    ) -> Tuple[str, str, str, str, str] | None:
        is_version_diff = bool(
            (fa.version_label or fb.version_label) and (fa.version_label.lower() != fb.version_label.lower())
        )
        topic_words = sorted((_content_tokens(fa.source_passage) & _content_tokens(fb.source_passage)))
        topic = " ".join(topic_words[:5]).title() or fa.subject or "Cross-Document Claim"

        if fa.fact_type == fb.fact_type and fa.fact_type in ("monetary", "percentage", "numerical_limit"):
            if fa.normalized_value is None or fb.normalized_value is None:
                return None
            if fa.fact_type == "monetary" and fa.unit and fb.unit and fa.unit != fb.unit:
                return None
            va, vb = fa.normalized_value, fb.normalized_value
            if max(abs(va), abs(vb)) == 0:
                return None
            rel_diff = abs(va - vb) / max(abs(va), abs(vb))
            if rel_diff <= 0.01:
                return None
            if sim < 0.30:
                return None

            if is_version_diff:
                cat = "Different versions of information"
                sev = "medium"
            else:
                cat = "Numerical discrepancy"
                sev = "high" if rel_diff >= 0.15 else "medium"

            summary = f"Conflicting {fa.fact_type} figure for '{topic}': {fa.value_text} vs {fb.value_text}."
            explanation = (
                f"{fa.document_name} (Page {fa.page_number}) states '{fa.value_text}', whereas "
                f"{fb.document_name} (Page {fb.page_number}) states '{fb.value_text}' "
                f"(relative variance: {rel_diff * 100:.1f}%). "
                + (
                    f"Version indicators differ ({fa.version_label or 'unspecified'} vs {fb.version_label or 'unspecified'}), suggesting a possible revision."
                    if is_version_diff
                    else "Both passages reference the same subject without distinct reporting-period qualifiers."
                )
            )
            return cat, sev, topic, summary, explanation

        if fa.fact_type == "date" and fb.fact_type == "date":
            if fa.normalized_value is None or fb.normalized_value is None:
                return None
            if abs(fa.normalized_value - fb.normalized_value) < 1.0:
                return None
            if sim < 0.36:
                return None
            cat = "Different versions of information" if is_version_diff else "Date inconsistency"
            sev = "high" if ("deadline" in (fa.unit, fb.unit)) else "medium"
            summary = f"Date discrepancy on '{topic}': {fa.value_text} vs {fb.value_text}."
            explanation = (
                f"{fa.document_name} (Page {fa.page_number}) specifies {fa.value_text}, whereas "
                f"{fb.document_name} (Page {fb.page_number}) specifies {fb.value_text}."
            )
            return cat, sev, topic, summary, explanation

        if {fa.fact_type, fb.fact_type} <= {"obligation", "exception"} and sim >= 0.34:
            pa_low = fa.source_passage.lower()
            pb_low = fb.source_passage.lower()
            a_neg = any(w in pa_low for w in NEGATION_WORDS)
            b_neg = any(w in pb_low for w in NEGATION_WORDS)
            a_aff = any(w in pa_low for w in AFFIRM_WORDS)
            b_aff = any(w in pb_low for w in AFFIRM_WORDS)
            if (a_neg and b_aff and not b_neg) or (b_neg and a_aff and not a_neg):
                cat = "Direct contradiction" if sim >= 0.40 else "Potential inconsistency requiring human review"
                sev = "high" if cat == "Direct contradiction" else "medium"
                summary = f"Conflicting rule/obligation on '{topic}'."
                explanation = (
                    f"{fa.document_name} (Page {fa.page_number}) and {fb.document_name} (Page {fb.page_number}) "
                    f"express opposing requirement/exemption terms regarding '{topic}'. Human review recommended."
                )
                return cat, sev, topic, summary, explanation

        return None


contradiction_detector = ContradictionDetector()
