"""Relationship strength prediction from SMS communication patterns."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from acip.modules.intelligence.domain.services.inference_metadata import InferenceResult
from acip.modules.intelligence.domain.services.nlp_heuristics import sentiment_numeric


def predict_relationship_strength(
    message_count: int,
    mutual: bool,
    avg_sentiment_score: Decimal,
    unique_days: int,
) -> InferenceResult:
    """Predict relationship strength from SMS-derived signals."""
    if message_count == 0:
        return InferenceResult(
            value="0",
            confidence_score=Decimal("0.0"),
            explanation="No SMS messages between parties — cannot predict relationship",
        )

    volume_factor = min(Decimal(message_count) / Decimal("50"), Decimal("1"))
    mutual_factor = Decimal("1") if mutual else Decimal("0.6")
    sentiment_factor = (avg_sentiment_score + Decimal("1")) / Decimal("2")
    continuity_factor = min(Decimal(unique_days) / Decimal("14"), Decimal("1"))

    strength = (
        volume_factor * Decimal("0.35")
        + mutual_factor * Decimal("0.25")
        + sentiment_factor * Decimal("0.20")
        + continuity_factor * Decimal("0.20")
    ).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)

    confidence = min(
        Decimal("0.5") + volume_factor * Decimal("0.3") + continuity_factor * Decimal("0.2"),
        Decimal("0.92"),
    ).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    explanation = (
        f"Predicted from {message_count} messages over {unique_days} day(s); "
        f"mutual={'yes' if mutual else 'no'}; avg sentiment={avg_sentiment_score}"
    )
    return InferenceResult(
        value=str(strength),
        confidence_score=confidence,
        explanation=explanation,
        supporting_evidence=f"messages={message_count},days={unique_days},mutual={mutual}",
    )


def aggregate_sentiment(labels: list[str]) -> Decimal:
    """Average sentiment numeric score from labels."""
    if not labels:
        return Decimal("0")
    total = sum(sentiment_numeric(label) for label in labels)
    return (total / Decimal(len(labels))).quantize(Decimal("0.0001"))
