"""Intent classification and entity extraction — no LLM hallucination risk."""

from __future__ import annotations

import re
from decimal import Decimal, ROUND_HALF_UP

from acip.modules.copilot.application.dtos.copilot_dtos import ClassifiedQuestion, CopilotIntent

_PHONE_ID_RE = re.compile(r"\bphone\s*(?:id\s*)?#?(\d+)\b", re.I)
_E164_RE = re.compile(r"\+?\d{10,15}")

_INTENT_PATTERNS: list[tuple[CopilotIntent, tuple[str, ...], Decimal]] = [
    (
        CopilotIntent.TOP_CONTACTS,
        (
            "communicates most",
            "communicate most",
            "top contact",
            "who talks to",
            "most frequent contact",
            "main contact",
        ),
        Decimal("0.92"),
    ),
    (
        CopilotIntent.MONTHLY_SUMMARY,
        (
            "summarize last month",
            "summary last month",
            "last month summary",
            "monthly summary",
            "summarize the past month",
            "past month",
        ),
        Decimal("0.90"),
    ),
    (
        CopilotIntent.FIND_FINANCE_SMS,
        (
            "finance sms",
            "financial sms",
            "find finance",
            "payment message",
            "bank transfer sms",
            "money message",
        ),
        Decimal("0.88"),
    ),
    (
        CopilotIntent.COMMUNICATION_SPIKES,
        (
            "communication spike",
            "activity spike",
            "spike in",
            "surge in",
            "anomaly",
            "unusual activity",
            "peak activity",
        ),
        Decimal("0.87"),
    ),
    (
        CopilotIntent.COMPARE_PHONES,
        (
            "compare",
            "versus",
            " vs ",
            "difference between",
            "contrast",
        ),
        Decimal("0.85"),
    ),
]


def classify_question(
    question: str,
    phone_id: int | None = None,
    phone_id_b: int | None = None,
) -> ClassifiedQuestion:
    """Rule-based intent detection with phone ID extraction."""
    lowered = question.lower().strip()

    intent = CopilotIntent.GENERAL
    confidence = Decimal("0.55")

    for candidate, phrases, conf in _INTENT_PATTERNS:
        if any(p in lowered for p in phrases):
            intent = candidate
            confidence = conf
            break

    extracted_ids = [int(m.group(1)) for m in _PHONE_ID_RE.finditer(question)]
    pid = phone_id or (extracted_ids[0] if extracted_ids else None)
    pid_b = phone_id_b or (extracted_ids[1] if len(extracted_ids) > 1 else None)

    if intent == CopilotIntent.COMPARE_PHONES and pid_b is None and len(extracted_ids) >= 2:
        pid_b = extracted_ids[1]

    search_terms = question if intent == CopilotIntent.FIND_FINANCE_SMS else None

    return ClassifiedQuestion(
        intent=intent,
        confidence=confidence.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
        phone_id=pid,
        phone_id_b=pid_b,
        search_terms=search_terms,
    )
