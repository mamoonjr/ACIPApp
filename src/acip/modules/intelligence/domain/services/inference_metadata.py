"""Shared inference metadata helpers."""

from dataclasses import dataclass
from decimal import Decimal

from acip.shared_kernel.infrastructure.database.models.ai import INFERENCE_DISCLAIMER


@dataclass(frozen=True)
class InferenceResult:
    """Base inference output — never presented as fact without metadata."""

    value: str
    confidence_score: Decimal
    explanation: str
    supporting_evidence: str | None = None
    model_version: str = "heuristic-v1"
    inference_disclaimer: str = INFERENCE_DISCLAIMER
