import re
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Tuple


@dataclass
class ExtractedFactItem:
    fact_type: str  # monetary, date, percentage, numerical_limit, obligation, exception, condition, entity, statement
    subject: str
    metric_key: str
    value_text: str
    normalized_value: Optional[float]
    unit: str
    context_period: str
    version_label: str
    source_passage: str
    page_number: int
    confidence: float


SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")

MONETARY_RE = re.compile(
    r"(?P<currency>₹|Rs\.?|INR|USD|\$|EUR|€|GBP|£)\s*(?P<num>[\d,]+(?:\.\d+)?)\s*(?P<scale>crore|crores|lakh|lakhs|million|billion|thousand|M|B|K)?\b",
    re.IGNORECASE,
)

PERCENT_RE = re.compile(r"(?P<num>\d+(?:\.\d+)?)\s*%")

DATE_RE = re.compile(
    r"\b(?P<date>(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2},?\s+\d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{4})\b",
    re.IGNORECASE,
)

LIMIT_RE = re.compile(
    r"\b(?:maximum|minimum|cap|limit|ceiling|threshold|not\s+exceed(?:ing)?|up\s+to|at\s+least|within)\s+(?:of\s+)?(?P<val>(?:₹|Rs\.?|INR|USD|\$|EUR|€)?\s*[\d,]+(?:\.\d+)?(?:\s*(?:%|days?|months?|years?|crores?|lakhs?|million|billion|hours?|pages?|MB|GB))?)",
    re.IGNORECASE,
)

PERIOD_RE = re.compile(r"\b(FY\s*\d{4}(?:-\d{2,4})?|Q[1-4]\s*\d{4}|20\d{2}-20\d{2}|20\d{2})\b", re.IGNORECASE)
VERSION_RE = re.compile(r"\b(v\d+(?:\.\d+)?|version\s+\d+(?:\.\d+)?|draft|final|revised|amendment\s+\d+|addendum\s+[A-Z0-9]+)\b", re.IGNORECASE)

OBLIGATION_RE = re.compile(r"\b(shall|must|is\s+required\s+to|are\s+required\s+to|mandated\s+to|obligated\s+to|liable\s+to|compulsory)\b", re.IGNORECASE)
EXCEPTION_RE = re.compile(r"\b(except(?:\s+that|\s+for)?|unless|provided\s+that|excluding|exempt(?:ed|ion)?|waiver|notwithstanding|save\s+for)\b", re.IGNORECASE)
CONDITION_RE = re.compile(r"\b(subject\s+to|contingent\s+upon|on\s+condition\s+that|in\s+the\s+event\s+that|if\s+and\s+only\s+if|provided\s+however)\b", re.IGNORECASE)
DEADLINE_RE = re.compile(r"\b(deadline|due\s+(?:date|by|on)|on\s+or\s+before|no\s+later\s+than|expir(?:es?|ing)\s+on|effective\s+from|commencing\s+on)\b", re.IGNORECASE)

ENTITY_ORG_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9&.\-]+(?:\s+[A-Z][A-Za-z0-9&.\-]+){0,4}\s+(?:Ltd\.?|Limited|Inc\.?|Corp\.?|Corporation|Authority|Ministry|Department|Commission|Committee|Bank|Institute|Foundation|Agency|Board))\b"
)

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "was", "were", "are", "has", "have",
    "had", "will", "shall", "must", "been", "being", "into", "under", "total", "project",
    "report", "document", "section", "page", "table", "per", "for", "all", "its", "their",
}


def _normalize_money(currency: str, num_str: str, scale: str) -> Tuple[Optional[float], str]:
    try:
        val = float(num_str.replace(",", ""))
    except ValueError:
        return None, currency
    sc = (scale or "").lower()
    mult = 1.0
    if sc in ("lakh", "lakhs"):
        mult = 1e5
    elif sc in ("crore", "crores"):
        mult = 1e7
    elif sc in ("thousand", "k"):
        mult = 1e3
    elif sc in ("million", "m"):
        mult = 1e6
    elif sc in ("billion", "b"):
        mult = 1e9
    curr = currency.upper().replace("RS.", "INR").replace("RS", "INR").replace("₹", "INR").replace("$", "USD").replace("€", "EUR").replace("£", "GBP")
    return val * mult, curr


def _parse_date_timestamp(date_str: str) -> Optional[float]:
    clean = date_str.strip().replace(",", "")
    for fmt in ("%B %d %Y", "%b %d %Y", "%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y"):
        try:
            dt = datetime.strptime(clean, fmt)
            return float(dt.toordinal())
        except ValueError:
            continue
    return None


def _derive_metric_key(sentence: str) -> str:
    # Extract normalized topic keywords around numbers/facts for cross-doc alignment
    words = re.findall(r"[a-zA-Z]{3,}", sentence.lower())
    filtered = [w for w in words if w not in STOPWORDS and w not in {"crore", "crores", "lakh", "lakhs", "million", "billion", "percent", "inr", "usd"}]
    return "_".join(filtered[:5]) if filtered else "general_statement"


def _extract_subject(sentence: str) -> str:
    m = ENTITY_ORG_RE.search(sentence)
    if m:
        return m.group(1).strip()
    words = [w for w in sentence.strip().split()[:6]]
    return " ".join(words).rstrip(",.;:")


class FactExtractor:
    """Extracts structured, page-anchored facts, figures, deadlines, obligations, and exceptions."""

    def extract_from_page(self, page_text: str, page_number: int) -> List[ExtractedFactItem]:
        if not page_text.strip():
            return []

        sentences = [s.strip() for s in SENTENCE_SPLIT_RE.split(page_text) if len(s.strip()) >= 15]
        facts: List[ExtractedFactItem] = []
        seen_keys = set()

        for sent in sentences:
            if len(sent) > 650:
                sent = sent[:650].rsplit(" ", 1)[0] + "..."

            period_m = PERIOD_RE.search(sent)
            context_period = period_m.group(1).upper() if period_m else ""
            ver_m = VERSION_RE.search(sent)
            version_label = ver_m.group(1) if ver_m else ""
            metric_key = _derive_metric_key(sent)
            subject = _extract_subject(sent)

            # 1. Monetary values
            for m in MONETARY_RE.finditer(sent):
                val_txt = m.group(0).strip()
                norm_val, unit = _normalize_money(m.group("currency"), m.group("num"), m.group("scale") or "")
                key = ("monetary", page_number, val_txt, metric_key)
                if key not in seen_keys:
                    seen_keys.add(key)
                    facts.append(
                        ExtractedFactItem(
                            fact_type="monetary",
                            subject=subject,
                            metric_key=metric_key,
                            value_text=val_txt,
                            normalized_value=norm_val,
                            unit=unit,
                            context_period=context_period,
                            version_label=version_label,
                            source_passage=sent,
                            page_number=page_number,
                            confidence=0.92,
                        )
                    )

            # 2. Percentages
            for m in PERCENT_RE.finditer(sent):
                val_txt = m.group(0).strip()
                try:
                    norm_val = float(m.group("num"))
                except ValueError:
                    norm_val = None
                key = ("percentage", page_number, val_txt, metric_key)
                if key not in seen_keys:
                    seen_keys.add(key)
                    facts.append(
                        ExtractedFactItem(
                            fact_type="percentage",
                            subject=subject,
                            metric_key=metric_key,
                            value_text=val_txt,
                            normalized_value=norm_val,
                            unit="%",
                            context_period=context_period,
                            version_label=version_label,
                            source_passage=sent,
                            page_number=page_number,
                            confidence=0.90,
                        )
                    )

            # 3. Dates & Deadlines
            is_deadline = bool(DEADLINE_RE.search(sent))
            for m in DATE_RE.finditer(sent):
                val_txt = m.group("date").strip()
                norm_val = _parse_date_timestamp(val_txt)
                key = ("date", page_number, val_txt, metric_key)
                if key not in seen_keys:
                    seen_keys.add(key)
                    facts.append(
                        ExtractedFactItem(
                            fact_type="date",
                            subject="Deadline" if is_deadline else subject,
                            metric_key=metric_key,
                            value_text=val_txt,
                            normalized_value=norm_val,
                            unit="deadline" if is_deadline else "date",
                            context_period=context_period,
                            version_label=version_label,
                            source_passage=sent,
                            page_number=page_number,
                            confidence=0.90,
                        )
                    )

            # 4. Numerical limits
            for m in LIMIT_RE.finditer(sent):
                val_txt = m.group(0).strip()
                num_search = re.search(r"[\d,]+(?:\.\d+)?", m.group("val"))
                norm_val = float(num_search.group(0).replace(",", "")) if num_search else None
                key = ("numerical_limit", page_number, val_txt)
                if key not in seen_keys:
                    seen_keys.add(key)
                    facts.append(
                        ExtractedFactItem(
                            fact_type="numerical_limit",
                            subject=subject,
                            metric_key=metric_key,
                            value_text=val_txt,
                            normalized_value=norm_val,
                            unit="limit",
                            context_period=context_period,
                            version_label=version_label,
                            source_passage=sent,
                            page_number=page_number,
                            confidence=0.87,
                        )
                    )

            # 5. Exceptions
            if EXCEPTION_RE.search(sent):
                key = ("exception", page_number, sent[:80])
                if key not in seen_keys:
                    seen_keys.add(key)
                    facts.append(
                        ExtractedFactItem(
                            fact_type="exception",
                            subject=subject,
                            metric_key=metric_key,
                            value_text=EXCEPTION_RE.search(sent).group(0),
                            normalized_value=None,
                            unit="clause",
                            context_period=context_period,
                            version_label=version_label,
                            source_passage=sent,
                            page_number=page_number,
                            confidence=0.88,
                        )
                    )

            # 6. Conditions
            if CONDITION_RE.search(sent):
                key = ("condition", page_number, sent[:80])
                if key not in seen_keys:
                    seen_keys.add(key)
                    facts.append(
                        ExtractedFactItem(
                            fact_type="condition",
                            subject=subject,
                            metric_key=metric_key,
                            value_text=CONDITION_RE.search(sent).group(0),
                            normalized_value=None,
                            unit="clause",
                            context_period=context_period,
                            version_label=version_label,
                            source_passage=sent,
                            page_number=page_number,
                            confidence=0.86,
                        )
                    )

            # 7. Legal/Policy Obligations
            if OBLIGATION_RE.search(sent):
                key = ("obligation", page_number, sent[:80])
                if key not in seen_keys:
                    seen_keys.add(key)
                    facts.append(
                        ExtractedFactItem(
                            fact_type="obligation",
                            subject=subject,
                            metric_key=metric_key,
                            value_text=OBLIGATION_RE.search(sent).group(0),
                            normalized_value=None,
                            unit="obligation",
                            context_period=context_period,
                            version_label=version_label,
                            source_passage=sent,
                            page_number=page_number,
                            confidence=0.85,
                        )
                    )

            # 8. Named Organizations / Entities
            for m in ENTITY_ORG_RE.finditer(sent):
                org_name = m.group(1).strip()
                key = ("entity", page_number, org_name)
                if key not in seen_keys:
                    seen_keys.add(key)
                    facts.append(
                        ExtractedFactItem(
                            fact_type="entity",
                            subject=org_name,
                            metric_key=metric_key,
                            value_text=org_name,
                            normalized_value=None,
                            unit="organization",
                            context_period=context_period,
                            version_label=version_label,
                            source_passage=sent,
                            page_number=page_number,
                            confidence=0.82,
                        )
                    )

        return facts


fact_extractor = FactExtractor()
