"""Bilingual (Arabic/English) heuristic NLP for SMS intelligence."""

from __future__ import annotations

import re
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP

from acip.modules.intelligence.domain.services.inference_metadata import InferenceResult

ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]+")
LATIN_RE = re.compile(r"[A-Za-z]+")

EN_STOPWORDS = frozenset(
    "a an the and or but in on at to for of is are was were be been being have has had "
    "do does did will would could should may might shall can i you he she it we they this that "
    "with from as by not no yes ok".split()
)
AR_STOPWORDS = frozenset(
    "في من على الى عن مع هذا هذه ذلك تلك هو هي هم هن انت انتم كان كانت يكون "
    "لا نعم و او لكن عند عندما حيث ما الذي التي".split()
)

CLASSIFICATION_RULES: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "financial": (
        ("payment", "transfer", "bank", "invoice", "salary", "account", "balance", "card"),
        ("دفع", "تحويل", "بنك", "فاتورة", "راتب", "حساب", "رصيد", "بطاقة"),
    ),
    "promotional": (
        ("offer", "discount", "sale", "promo", "free", "subscribe", "unsubscribe"),
        ("عرض", "خصم", "تخفيض", "مجاني", "اشترك", "إلغاء"),
    ),
    "scheduling": (
        ("meeting", "appointment", "schedule", "tomorrow", "today", "reminder"),
        ("موعد", "اجتماع", "غدا", "اليوم", "تذكير", "جدول"),
    ),
    "personal": (
        ("hello", "hi", "thanks", "family", "love", "miss", "home"),
        ("مرحبا", "شكرا", "عائلة", "حب", "بيت", "أهلا"),
    ),
    "travel": (
        ("flight", "hotel", "booking", "airport", "ticket", "travel"),
        ("رحلة", "فندق", "حجز", "مطار", "تذكرة", "سفر"),
    ),
    "health": (
        ("doctor", "hospital", "medicine", "appointment", "clinic", "health"),
        ("طبيب", "مستشفى", "دواء", "عيادة", "صحة"),
    ),
    "legal": (
        ("contract", "lawyer", "court", "legal", "agreement", "lawsuit"),
        ("عقد", "محامي", "محكمة", "قانون", "اتفاق", "دعوى"),
    ),
}

TOPIC_RULES: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "money_transfer": (("transfer", "wire", "send money"), ("تحويل", "حوالة")),
    "customer_support": (("support", "help desk", "ticket"), ("دعم", "مساعدة", "شكوى")),
    "verification": (("otp", "code", "verify", "pin"), ("رمز", "تحقق", "كلمة سر")),
    "social": (("party", "dinner", "coffee", "friend"), ("عشاء", "قهوة", "صديق")),
}

RISK_PATTERNS: dict[str, tuple[tuple[str, ...], tuple[str, ...], str, Decimal]] = {
    "urgency_pressure": (
        ("urgent", "immediately", "act now", "limited time", "expire"),
        ("عاجل", "فورا", "الآن", "محدود", "ينتهي"),
        "HIGH",
        Decimal("0.75"),
    ),
    "financial_request": (
        ("send money", "wire transfer", "bitcoin", "gift card", "bank details"),
        ("أرسل مال", "حوالة", "بيتكوين", "بطاقة هدية", "تفاصيل البنك"),
        "HIGH",
        Decimal("0.80"),
    ),
    "threat_language": (
        ("threat", "kill", "harm", "expose", "blackmail"),
        ("تهديد", "قتل", "أذى", "ابتزاز", "فضيحة"),
        "CRITICAL",
        Decimal("0.85"),
    ),
    "suspicious_link": (
        ("http://", "https://", "bit.ly", "click here"),
        ("http://", "https://", "اضغط هنا", "رابط"),
        "MEDIUM",
        Decimal("0.70"),
    ),
}

NER_PATTERNS: list[tuple[str, re.Pattern[str], Decimal]] = [
    ("PHONE", re.compile(r"\+?\d[\d\s\-()]{7,}\d"), Decimal("0.90")),
    ("EMAIL", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), Decimal("0.95")),
    ("MONEY", re.compile(r"(?:SAR|USD|EUR|ريال|\$|€)\s?\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?\s?(?:SAR|USD|ريال)"), Decimal("0.85")),
    ("DATE", re.compile(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}"), Decimal("0.80")),
]

SENTIMENT_POSITIVE = (
    ("good", "great", "thanks", "happy", "love", "excellent", "welcome"),
    ("شكرا", "ممتاز", "سعيد", "حب", "أهلا", "جيد"),
)
SENTIMENT_NEGATIVE = (
    ("bad", "angry", "hate", "terrible", "complaint", "refund", "fraud"),
    ("سيء", "غاضب", "كره", "شكوى", "استرجاع", "احتيال"),
)


def _quantize(score: float | Decimal) -> Decimal:
    return Decimal(str(score)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def detect_language(text: str) -> InferenceResult:
    """Detect Arabic or English from character distribution."""
    if not text or not text.strip():
        return InferenceResult(
            value="unknown",
            confidence_score=Decimal("0.0"),
            explanation="Empty message body — language cannot be inferred",
        )

    arabic_chars = sum(len(m.group()) for m in ARABIC_RE.finditer(text))
    latin_chars = sum(len(m.group()) for m in LATIN_RE.finditer(text))
    total = arabic_chars + latin_chars
    if total == 0:
        return InferenceResult(
            value="unknown",
            confidence_score=Decimal("0.3"),
            explanation="No alphabetic script detected; defaulting to unknown",
        )

    ar_ratio = arabic_chars / total
    if ar_ratio >= 0.4:
        lang = "ar"
        confidence = min(0.5 + ar_ratio * 0.5, 0.98)
        explanation = f"Arabic script ratio {ar_ratio:.2f} exceeds detection threshold"
    else:
        lang = "en"
        confidence = min(0.5 + (1 - ar_ratio) * 0.5, 0.98)
        explanation = f"Latin script dominant (Arabic ratio {ar_ratio:.2f})"

    return InferenceResult(
        value=lang,
        confidence_score=_quantize(confidence),
        explanation=explanation,
        supporting_evidence=text[:200],
    )


def classify_message(text: str, language: str) -> InferenceResult:
    """Classify SMS into a high-level category."""
    lowered = text.lower()
    scores: Counter[str] = Counter()
    evidence: dict[str, list[str]] = {}

    for category, (en_kw, ar_kw) in CLASSIFICATION_RULES.items():
        for kw in en_kw + ar_kw:
            if kw in lowered or kw in text:
                scores[category] += 1
                evidence.setdefault(category, []).append(kw)

    if not scores:
        return InferenceResult(
            value="general",
            confidence_score=Decimal("0.55"),
            explanation="No classification keywords matched; assigned general category",
            supporting_evidence=text[:200],
        )

    best, count = scores.most_common(1)[0]
    confidence = min(0.6 + count * 0.1, 0.95)
    return InferenceResult(
        value=best,
        confidence_score=_quantize(confidence),
        explanation=f"Matched {count} keyword(s) for category '{best}'",
        supporting_evidence=", ".join(evidence[best][:5]),
    )


def detect_topics(text: str) -> list[InferenceResult]:
    """Detect one or more topical labels."""
    lowered = text.lower()
    results: list[InferenceResult] = []
    for topic, (en_kw, ar_kw) in TOPIC_RULES.items():
        matches = [kw for kw in en_kw + ar_kw if kw in lowered or kw in text]
        if matches:
            results.append(
                InferenceResult(
                    value=topic,
                    confidence_score=_quantize(min(0.65 + len(matches) * 0.1, 0.92)),
                    explanation=f"Topic '{topic}' inferred from keyword matches",
                    supporting_evidence=", ".join(matches),
                )
            )
    if not results:
        results.append(
            InferenceResult(
                value="general",
                confidence_score=Decimal("0.50"),
                explanation="No specific topic keywords detected",
            )
        )
    return results


def extract_keywords(text: str, language: str, limit: int = 10) -> list[tuple[str, Decimal, Decimal]]:
    """Extract keywords with relevance and confidence scores."""
    tokens = re.findall(r"[\u0600-\u06FF]+|[A-Za-z]{3,}", text)
    stop = AR_STOPWORDS if language == "ar" else EN_STOPWORDS
    filtered = [t.lower() if t.isascii() else t for t in tokens if t.lower() not in stop and len(t) > 2]
    counts = Counter(filtered)
    if not counts:
        return []

    max_count = counts.most_common(1)[0][1]
    results: list[tuple[str, Decimal, Decimal]] = []
    for word, count in counts.most_common(limit):
        relevance = _quantize(count / max_count)
        confidence = _quantize(min(0.5 + count * 0.15, 0.90))
        results.append((word, relevance, confidence))
    return results


def extract_entities(text: str) -> list[tuple[str, str, int, int, Decimal]]:
    """Extract named entities: (type, mention, start, end, confidence)."""
    entities: list[tuple[str, str, int, int, Decimal]] = []
    for entity_type, pattern, confidence in NER_PATTERNS:
        for match in pattern.finditer(text):
            entities.append(
                (entity_type, match.group(), match.start(), match.end(), confidence)
            )
    return entities


def analyze_sentiment(text: str, language: str) -> InferenceResult:
    """Rule-based sentiment with score in [-1, 1] encoded as label + confidence."""
    lowered = text.lower()
    pos = sum(1 for kw in SENTIMENT_POSITIVE[0] + SENTIMENT_POSITIVE[1] if kw in lowered or kw in text)
    neg = sum(1 for kw in SENTIMENT_NEGATIVE[0] + SENTIMENT_NEGATIVE[1] if kw in lowered or kw in text)

    if pos == 0 and neg == 0:
        return InferenceResult(
            value="neutral",
            confidence_score=Decimal("0.60"),
            explanation="No sentiment keywords detected",
            supporting_evidence=text[:150],
        )

    if pos > neg:
        label = "positive"
        score = pos / (pos + neg)
    elif neg > pos:
        label = "negative"
        score = neg / (pos + neg)
    else:
        label = "mixed"
        score = 0.5

    return InferenceResult(
        value=label,
        confidence_score=_quantize(min(0.55 + score * 0.4, 0.92)),
        explanation=f"Positive signals: {pos}, negative signals: {neg}",
        supporting_evidence=text[:150],
    )


def detect_risk_indicators(text: str) -> list[tuple[str, str, Decimal, Decimal, str]]:
    """Return (indicator_type, severity, risk_score, confidence, explanation)."""
    lowered = text.lower()
    indicators: list[tuple[str, str, Decimal, Decimal, str]] = []
    for indicator_type, (en_kw, ar_kw, severity, base_conf) in RISK_PATTERNS.items():
        matches = [kw for kw in en_kw + ar_kw if kw in lowered or kw in text]
        if matches:
            risk_score = _quantize(min(0.5 + len(matches) * 0.15, 0.99))
            indicators.append(
                (
                    indicator_type,
                    severity,
                    risk_score,
                    base_conf,
                    f"Matched risk pattern '{indicator_type}': {', '.join(matches[:3])}",
                )
            )
    return indicators


def sentiment_numeric(label: str) -> Decimal:
    """Map sentiment label to numeric score."""
    mapping = {"positive": "0.75", "negative": "-0.75", "neutral": "0.0", "mixed": "0.0"}
    return Decimal(mapping.get(label, "0.0"))
