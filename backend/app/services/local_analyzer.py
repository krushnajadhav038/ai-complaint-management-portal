"""100% offline, zero-API-key complaint analyzer.

Performs deterministic product extraction, weighted multi-signal classification
into the five canonical complaint categories, urgency/priority scoring with a
human-readable rationale, and extractive summarization.
"""

import re

from app.models.complaint import ComplaintCategory, ComplaintPriority
from app.schemas.complaint import AIAnalysisResult

# Weighted keyword & phrase signals per complaint category
_CATEGORY_SIGNALS: dict[ComplaintCategory, list[tuple[str, float]]] = {
    ComplaintCategory.LATE_DELIVERY: [
        ("late delivery", 4.0),
        ("delayed", 3.0),
        ("late", 2.0),
        ("shipping", 2.0),
        ("shipment", 2.5),
        ("courier", 2.5),
        ("tracking", 2.0),
        ("in transit", 3.0),
        ("never arrived", 4.0),
        ("hasn't arrived", 3.5),
        ("has not arrived", 3.5),
        ("not arrived", 3.5),
        ("still waiting", 2.5),
        ("delivery date", 3.0),
        ("overdue", 3.0),
        ("arrived late", 4.0),
        ("days late", 4.0),
        ("weeks late", 4.5),
        ("behind schedule", 3.0),
        ("delivered", 1.2),
        ("package", 1.5),
        ("parcel", 1.8),
        ("eta", 2.0),
    ],
    ComplaintCategory.PRODUCT_BUG: [
        ("bug", 4.0),
        ("software", 3.0),
        ("firmware", 3.5),
        ("app", 2.5),
        ("application", 2.0),
        ("crash", 3.5),
        ("crashes", 3.5),
        ("crashing", 3.5),
        ("freezing", 3.0),
        ("freezes", 3.0),
        ("froze", 3.0),
        ("glitch", 3.5),
        ("error message", 3.5),
        ("error code", 3.5),
        ("error", 2.0),
        ("update", 1.5),
        ("bluetooth", 2.2),
        ("wifi", 2.2),
        ("wi-fi", 2.2),
        ("sync", 2.5),
        ("pairing", 2.5),
        ("login", 2.5),
        ("screen flicker", 3.0),
        ("disconnects", 3.0),
        ("disconnecting", 3.0),
        ("keeps restarting", 3.5),
        ("reboot loop", 4.0),
        ("not responding", 3.0),
        ("stops working", 2.0),
        ("stopped working", 2.0),
    ],
    ComplaintCategory.MANUFACTURING_ISSUE: [
        ("manufacturing", 4.0),
        ("defect", 3.5),
        ("defective", 3.8),
        ("cracked", 3.8),
        ("crack", 3.2),
        ("broken out of the box", 4.5),
        ("dead on arrival", 4.5),
        ("scratched", 3.0),
        ("dented", 3.2),
        ("dent", 2.8),
        ("warped", 3.5),
        ("loose weld", 4.0),
        ("paint", 2.2),
        ("peeling", 3.0),
        ("chipped", 3.0),
        ("rust", 3.2),
        ("rusted", 3.2),
        ("leaking", 3.2),
        ("overheating", 3.5),
        ("sparking", 4.5),
        ("smoke", 4.5),
        ("damaged inside", 3.5),
        ("factory", 3.0),
        ("poor quality", 2.8),
        ("bent frame", 3.8),
        ("bent", 2.5),
        ("shattered", 3.8),
        ("won't turn on", 3.0),
        ("will not turn on", 3.0),
        ("broken", 2.0),
    ],
    ComplaintCategory.INVOICE_ISSUE: [
        ("invoice", 4.5),
        ("billing", 4.0),
        ("billed", 3.5),
        ("overcharged", 4.5),
        ("overcharge", 4.5),
        ("charged twice", 4.5),
        ("double charged", 4.5),
        ("duplicate charge", 4.5),
        ("wrong amount", 3.8),
        ("wrong price", 3.5),
        ("receipt", 3.5),
        ("tax", 2.8),
        ("gst", 3.0),
        ("vat", 3.0),
        ("refund", 3.0),
        ("payment", 2.0),
        ("credit card", 2.5),
        ("statement", 2.5),
        ("discount not applied", 3.8),
        ("promo code", 2.5),
        ("wrong total", 3.5),
        ("extra fee", 3.2),
        ("charge", 1.8),
        ("money", 1.2),
    ],
    ComplaintCategory.ASSEMBLING_ISSUE: [
        ("assembling", 4.5),
        ("assembly", 4.5),
        ("assemble", 4.0),
        ("setup instructions", 3.8),
        ("instructions", 2.8),
        ("manual", 2.5),
        ("missing screws", 4.5),
        ("missing screw", 4.5),
        ("missing bolts", 4.5),
        ("missing parts", 4.0),
        ("missing bracket", 4.2),
        ("missing hardware", 4.2),
        ("screws", 2.5),
        ("bolts", 2.5),
        ("nuts", 2.0),
        ("allen key", 3.5),
        ("hex key", 3.5),
        ("misaligned", 4.0),
        ("holes don't align", 4.5),
        ("holes do not align", 4.5),
        ("won't fit together", 4.0),
        ("doesn't fit", 3.0),
        ("does not fit", 3.0),
        ("can't put it together", 4.2),
        ("cannot put it together", 4.2),
        ("install", 1.8),
        ("mounting", 2.5),
    ],
}

_LOW_PRIORITY_SIGNALS: list[tuple[str, float, str]] = [
    ("not urgent", 4.0, "Customer explicitly stated the issue is not urgent"),
    ("not an urgent", 4.0, "Customer explicitly stated the issue is not urgent"),
    ("no rush", 3.5, "Customer indicated there is no rush"),
    ("no hurry", 3.5, "Customer indicated there is no hurry"),
    ("not a big deal", 3.0, "Customer described the issue as minor"),
    ("minor issue", 3.0, "Customer described the issue as minor"),
    ("minor cosmetic", 3.0, "Only a minor cosmetic issue reported"),
    ("whenever you can", 2.5, "No immediate deadline requested"),
    ("when you have time", 2.5, "No immediate deadline requested"),
    ("already resolved", 3.5, "Issue is reported as already resolved"),
    ("working perfectly", 2.5, "Product is working normally"),
    ("works perfectly", 2.5, "Product is working normally"),
    ("works fine", 2.0, "Product is working normally"),
    ("price and other details are correct", 3.0, "Only non-financial invoice details need correction"),
    ("incorrect billing address", 2.0, "Administrative billing address update requested"),
    ("wrong billing address", 2.0, "Administrative billing address update requested"),
]

_NEGATION_RE = re.compile(
    r"\b(?:not|no|never|without|isn't|aren't|wasn't|weren't|don't|doesn't|didn't|hardly|barely)\s+(?:\w+\s+){0,2}$"
)

_HIGH_PRIORITY_SIGNALS: list[tuple[str, float, str]] = [
    ("safety", 4.0, "Mentions a potential safety concern"),
    ("hazard", 4.0, "Mentions a potential safety hazard"),
    ("spark", 4.5, "Reports electrical sparking hazard"),
    ("sparking", 4.5, "Reports electrical sparking hazard"),
    ("smoke", 4.5, "Reports smoke or overheating hazard"),
    ("fire", 5.0, "Reports potential fire risk"),
    ("injury", 5.0, "Reports an injury or bodily risk"),
    ("injured", 5.0, "Reports an injury"),
    ("shock", 4.5, "Reports an electric shock risk"),
    ("urgent", 3.5, "Customer marked the issue as urgent"),
    ("immediately", 3.0, "Customer requested immediate action"),
    ("emergency", 4.5, "Marked as an emergency"),
    ("unusable", 3.5, "Product is completely unusable"),
    ("completely broken", 3.5, "Product is completely non-functional"),
    ("dead on arrival", 3.5, "Product arrived dead on arrival"),
    ("won't turn on", 3.0, "Product fails to power on"),
    ("double charged", 3.2, "Duplicate billing charge reported"),
    ("charged twice", 3.2, "Duplicate billing charge reported"),
    ("overcharged", 2.8, "Billing overcharge reported"),
    ("overcharge", 2.8, "Billing overcharge reported"),
    ("fraud", 4.0, "Reports potential unauthorized charge"),
    ("unauthorized charge", 4.0, "Reports potential unauthorized charge"),
    ("critical", 3.5, "Critical impact described"),
    ("serious affecting", 3.0, "Issue is seriously affecting daily use"),
    ("seriously affecting", 3.0, "Issue is seriously affecting daily use"),
    ("deadline", 3.0, "Impacts a time-sensitive deadline"),
    ("daily work", 2.2, "Impacts customer daily work"),
    ("business", 2.2, "Impacts customer business operations"),
    ("weeks late", 3.2, "Severe delivery delay of multiple weeks"),
    ("never arrived", 3.0, "Shipment never arrived"),
    ("cancel", 2.5, "Customer threatens cancellation"),
    ("unacceptable", 2.5, "High customer dissatisfaction"),
    ("lawyer", 4.0, "Legal escalation mentioned"),
    ("refund", 1.8, "Refund requested"),
]

_MEDIUM_PRIORITY_SIGNALS: list[tuple[str, float, str]] = [
    ("haven't received", 2.5, "Order has not been received yet"),
    ("have not received", 2.5, "Order has not been received yet"),
    ("hasn't arrived", 2.5, "Order has not arrived yet"),
    ("has not arrived", 2.5, "Order has not arrived yet"),
    ("not received", 2.2, "Order has not been received yet"),
    ("still waiting", 2.0, "Customer is still waiting on resolution"),
    ("in transit", 1.8, "Shipment is delayed in transit"),
    ("in transition", 1.8, "Shipment is delayed in transit"),
    ("overdue", 2.2, "Delivery is overdue"),
    ("behind schedule", 2.0, "Delivery is behind schedule"),
    ("no proper response", 2.2, "Customer has not received a proper support response"),
    ("no response", 2.0, "Customer has not received a support response"),
    ("delay", 1.8, "Notable delivery delay reported"),
    ("delayed", 1.8, "Notable delivery delay reported"),
    ("late", 1.5, "Delivery arrived late"),
    ("missing", 2.0, "Missing parts or components reported"),
    ("wrong", 1.5, "Incorrect item or charge reported"),
    ("crash", 2.2, "Software/app crash affecting normal use"),
    ("crashes", 2.2, "Software/app crash affecting normal use"),
    ("crashing", 2.2, "Software/app crash affecting normal use"),
    ("glitch", 1.8, "Software glitch affecting normal use"),
    ("freezing", 2.0, "Product freezing during normal use"),
    ("freezes", 2.0, "Product freezing during normal use"),
    ("not working", 2.0, "Product feature is not working properly"),
    ("stopped working", 2.2, "Product stopped working"),
    ("leaking", 2.5, "Product is leaking"),
    ("leak", 2.2, "Product leak reported"),
    ("bug", 1.8, "Product bug affecting functionality"),
    ("defect", 2.0, "Product defect reported"),
    ("defective", 2.2, "Defective product reported"),
    ("cracked", 2.2, "Visible physical damage reported"),
    ("broken", 2.0, "Damaged product component reported"),
    ("misaligned", 2.0, "Assembly alignment problem reported"),
    ("instructions", 1.5, "Unclear instructions slowing setup"),
    ("frustrated", 1.8, "Customer expressed frustration"),
    ("frustrating", 1.8, "Customer expressed frustration"),
    ("disappointed", 1.5, "Customer expressed disappointment"),
    ("days", 1.0, "Multi-day issue impact"),
]

_STOP_PRODUCTS = {
    "i",
    "we",
    "it",
    "this",
    "that",
    "they",
    "order",
    "product",
    "item",
    "unit",
    "package",
    "parcel",
    "box",
    "delivery",
    "shipment",
    "invoice",
    "bill",
    "receipt",
    "account",
    "company",
    "support",
    "customer",
    "service",
    "team",
    "hello",
    "hi",
    "today",
    "yesterday",
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
    "morning",
    "afternoon",
    "evening",
    "issue",
    "problem",
    "complaint",
    "refund",
    "money",
    "card",
    "website",
    "phone",
    "call",
    "email",
    "please",
    "thank",
    "thanks",
    "sir",
    "madam",
}

_PRODUCT_PATTERNS = [
    # Explicit "for/about/regarding/ordered/purchased/bought/received the <Product Name>"
    re.compile(
        r"\b(?:ordered|purchased|bought|received|calling about|complaining about|issue with|problem with|wrong with|regarding)\s+"
        r"(?:a|an|the|my|our)?\s*"
        r"([A-Z][A-Za-z0-9\-]*(?:\s+(?:[A-Z0-9]|v\d)[A-Za-z0-9\-]*){0,3})"
    ),
    # Model / versioned product tokens (e.g., "SmartThermostat v3", "AeroChair Pro X2")
    re.compile(
        r"\b([A-Z][a-zA-Z]+(?:\s+(?:Pro|Max|Mini|Plus|Lite|Ultra|Air|Home|Office|Smart|[A-Z][a-zA-Z0-9]*))*(?:\s+(?:v\d+|X\d+|\d+[A-Za-z]?|[A-Z]\d+)))\b"
    ),
    # CamelCase / branded product names (e.g., "AeroChair", "SmartHub")
    re.compile(r"\b([A-Z][a-z]+[A-Z][A-Za-z0-9]*(?:\s+[A-Za-z0-9\-]+){0,2})\b"),
]

_COMMON_NOUN_PRODUCTS = [
    "chair",
    "desk",
    "table",
    "lamp",
    "laptop",
    "monitor",
    "keyboard",
    "mouse",
    "router",
    "thermostat",
    "headset",
    "headphones",
    "speaker",
    "camera",
    "printer",
    "scanner",
    "blender",
    "vacuum",
    "coffee maker",
    "air purifier",
    "fan",
    "heater",
    "refrigerator",
    "washer",
    "dryer",
    "oven",
    "microwave",
    "watch",
    "tracker",
    "phone",
    "tablet",
    "charger",
    "battery",
    "bike",
    "treadmill",
    "sofa",
    "bed",
    "wardrobe",
    "shelf",
    "bookshelf",
    "cabinet",
    "drill",
    "mattress",
]

_TRAILING_VERBS = {
    "is",
    "was",
    "are",
    "were",
    "has",
    "have",
    "had",
    "arrived",
    "came",
    "keeps",
    "stopped",
    "did",
    "does",
    "won't",
    "will",
    "would",
    "that",
    "which",
    "and",
    "but",
    "because",
    "on",
    "in",
    "at",
    "for",
    "from",
    "with",
    "frame",
    "screen",
    "app",
    "manual",
    "screws",
    "bolts",
    "box",
    "package",
}


def _clean_product_candidate(raw: str) -> str | None:
    words = raw.strip().strip(".,;:!?\"'()[]{}").split()
    while words and words[-1].lower() in _TRAILING_VERBS:
        words.pop()
    while words and words[0].lower() in {"the", "my", "our", "a", "an"}:
        words.pop(0)
    if not words:
        return None
    candidate = " ".join(words)
    if len(candidate) < 2 or candidate.lower() in _STOP_PRODUCTS:
        return None
    if len(words) == 1 and words[0].lower() in _STOP_PRODUCTS:
        return None
    return candidate[:160]


def _extract_product(transcript: str) -> str:
    for pattern in _PRODUCT_PATTERNS:
        for match in pattern.finditer(transcript):
            cleaned = _clean_product_candidate(match.group(1))
            if cleaned:
                return cleaned

    lower = transcript.lower()
    # Fallback: "my/the <adjective?> <common product noun>"
    for noun in sorted(_COMMON_NOUN_PRODUCTS, key=len, reverse=True):
        m = re.search(
            rf"\b(?:my|the|a|an|ordered|bought|received)\s+(?:([a-z0-9\-]+)\s+)?({re.escape(noun)})\b",
            lower,
        )
        if m:
            adj = m.group(1)
            ignored_adj = {"new", "old", "big", "small", "wrong", "broken", "damaged", "missing", "last"}
            if adj and adj not in ignored_adj and adj not in _STOP_PRODUCTS:
                return f"{adj.title()} {noun.title()}"
            return noun.title()

    return "Unspecified Product"


def _classify_category(transcript: str) -> ComplaintCategory:
    lower = transcript.lower()
    scores: dict[ComplaintCategory, float] = {c: 0.0 for c in ComplaintCategory}

    for category, signals in _CATEGORY_SIGNALS.items():
        for phrase, weight in signals:
            if " " in phrase or "-" in phrase:
                if phrase in lower:
                    scores[category] += weight
            else:
                if re.search(rf"\b{re.escape(phrase)}\b", lower):
                    scores[category] += weight

    best_category = max(
        ComplaintCategory,
        key=lambda c: scores[c],
    )
    if scores[best_category] == 0.0:
        return ComplaintCategory.PRODUCT_BUG
    return best_category


def _has_affirmative_match(
    lower: str, phrase: str, *, check_negation: bool = True
) -> bool:
    if " " in phrase or "-" in phrase:
        pattern = re.compile(re.escape(phrase))
    else:
        pattern = re.compile(rf"\b{re.escape(phrase)}\b")

    for match in pattern.finditer(lower):
        if not check_negation:
            return True
        # Inspect preceding words in the same sentence/clause for negations
        prefix_start = max(0, match.start() - 28)
        prefix = lower[prefix_start : match.start()]
        # Reset prefix at the most recent sentence/clause boundary
        clause_prefix = re.split(r"[.!?;,]", prefix)[-1]
        if not _NEGATION_RE.search(clause_prefix):
            return True
    return False


def _score_priority(
    transcript: str, category: ComplaintCategory
) -> tuple[ComplaintPriority, str]:
    lower = transcript.lower()
    high_score = 0.0
    medium_score = 0.0
    low_score = 0.0
    high_reasons: list[str] = []
    medium_reasons: list[str] = []
    low_reasons: list[str] = []

    for phrase, weight, reason in _LOW_PRIORITY_SIGNALS:
        if _has_affirmative_match(lower, phrase, check_negation=False):
            low_score += weight
            if reason not in low_reasons:
                low_reasons.append(reason)

    # Single-word/affirmative high-priority signals skip negated matches (e.g., "not urgent")
    _NON_NEGATED_HIGH_PHRASES = {"never arrived", "won't turn on"}
    for phrase, weight, reason in _HIGH_PRIORITY_SIGNALS:
        check_neg = phrase not in _NON_NEGATED_HIGH_PHRASES
        if _has_affirmative_match(lower, phrase, check_negation=check_neg):
            high_score += weight
            if reason not in high_reasons:
                high_reasons.append(reason)

    _NON_NEGATED_MED_PHRASES = {
        "haven't received",
        "have not received",
        "hasn't arrived",
        "has not arrived",
        "not received",
        "no proper response",
        "no response",
        "not working",
    }
    for phrase, weight, reason in _MEDIUM_PRIORITY_SIGNALS:
        check_neg = phrase not in _NON_NEGATED_MED_PHRASES
        if _has_affirmative_match(lower, phrase, check_negation=check_neg):
            medium_score += weight
            if reason not in medium_reasons:
                medium_reasons.append(reason)

    # Numeric delivery delay escalation (e.g. "more than 10 days", "14 days late")
    if category == ComplaintCategory.LATE_DELIVERY:
        day_counts = [int(m.group(1)) for m in re.finditer(r"\b(\d+)\s+days?\b", lower)]
        max_days = max(day_counts, default=0)
        if max_days >= 14:
            high_score += 3.0
            high_reasons.insert(0, f"Delivery delayed by {max_days} days")
        elif max_days >= 7:
            medium_score += 2.5
            medium_reasons.insert(0, f"Delivery delayed by over {max_days} days")

    # Strong exclamation tone contributes mildly to urgency
    if transcript.count("!") >= 2:
        high_score += 1.0

    # Explicit non-urgent / low-impact feedback wins unless there is a true severe hazard
    severe_override = any(
        w in lower
        for w in (
            "safety",
            "hazard",
            "spark",
            "smoke",
            "fire",
            "injury",
            "injured",
            "shock",
            "unusable",
            "double charged",
            "charged twice",
            "fraud",
            "unauthorized charge",
        )
    )
    if low_score >= 3.0 and not severe_override:
        primary_reason = (
            low_reasons[0]
            if low_reasons
            else "Customer indicated low urgency with no severe impact."
        )
        return ComplaintPriority.LOW, f"{primary_reason}."

    if high_score >= 3.0:
        primary_reason = (
            high_reasons[0] if high_reasons else "High urgency detected in complaint"
        )
        return ComplaintPriority.HIGH, f"{primary_reason}."

    # Subtract mild low-priority signals before deciding Medium vs Low
    effective_medium = medium_score - (low_score * 0.6)
    if high_score >= 1.5 or effective_medium >= 1.5 or (
        category == ComplaintCategory.MANUFACTURING_ISSUE and low_score < 2.0
    ):
        primary_reason = (
            medium_reasons[0]
            if medium_reasons
            else (
                high_reasons[0]
                if high_reasons
                else f"Moderate urgency assigned for {category.value}"
            )
        )
        return ComplaintPriority.MEDIUM, f"{primary_reason}."

    return (
        ComplaintPriority.LOW,
        low_reasons[0] + "."
        if low_reasons
        else "No urgent safety, outage, or severe billing impact detected.",
    )


def _summarize(transcript: str, product: str, category: ComplaintCategory) -> str:
    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+", " ".join(transcript.split()))
        if len(s.strip()) > 6
    ]
    if not sentences:
        trimmed = transcript.strip()
        return trimmed[:580] if len(trimmed) > 580 else trimmed

    if len(sentences) <= 2:
        summary = " ".join(sentences)
    else:
        # Score sentences containing category/priority terms or concrete nouns
        all_terms = [
            term for term, _ in _CATEGORY_SIGNALS[category]
        ] + [term for term, _, _ in _HIGH_PRIORITY_SIGNALS]

        def _sentence_score(idx: int, text: str) -> float:
            low = text.lower()
            score = sum(1.0 for t in all_terms if t in low)
            if product != "Unspecified Product" and product.lower() in low:
                score += 1.5
            # Remove pure greeting sentences
            if idx == 0 and re.match(
                r"^(hi|hello|hey|good morning|good afternoon|good evening)[,!.\s]",
                low,
            ):
                score -= 2.0
            return score

        ranked = sorted(
            enumerate(sentences),
            key=lambda pair: (_sentence_score(pair[0], pair[1]), -pair[0]),
            reverse=True,
        )
        chosen_indices = sorted(idx for idx, _ in ranked[:2])
        summary = " ".join(sentences[i] for i in chosen_indices)

    if len(summary) > 580:
        summary = summary[:577].rstrip() + "..."
    return summary


def analyze_transcript_locally(transcript: str) -> AIAnalysisResult:
    cleaned = transcript.strip()
    product = _extract_product(cleaned)
    category = _classify_category(cleaned)
    priority, reason = _score_priority(cleaned, category)
    summary = _summarize(cleaned, product, category)

    return AIAnalysisResult(
        product=product,
        category=category,
        summary=summary,
        priority=priority,
        priority_reason=reason,
    )
