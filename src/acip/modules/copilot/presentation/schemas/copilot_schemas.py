"""Copilot API schemas."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class CopilotAskRequestSchema(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    phone_id: int | None = None
    phone_id_b: int | None = None
    lookback_days: int = Field(default=30, ge=1, le=365)


class EvidenceRecordSchema(BaseModel):
    source_type: str
    source_name: str
    record_id: str
    excerpt: str
    citation: str
    metadata: dict[str, str | int | float | None] = Field(default_factory=dict)


class BehavioralPatternSchema(BaseModel):
    pattern_type: str
    title_ar: str
    description_ar: str
    confidence_score: Decimal
    source_layer: str
    is_inference: bool = True
    context_type: str | None = None


class CopilotAnswerSchema(BaseModel):
    question: str
    intent: str
    answer_text: str
    confidence_score: Decimal
    evidence: list[EvidenceRecordSchema]
    evidence_count: int
    generated_at: datetime
    disclaimer: str
    no_data: bool
    behavioral_patterns: list[BehavioralPatternSchema] = Field(default_factory=list)
