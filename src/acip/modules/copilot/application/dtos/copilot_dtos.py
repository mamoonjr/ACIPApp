"""Copilot DTOs — evidence-grounded responses only."""

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum


class CopilotIntent(StrEnum):
    TOP_CONTACTS = "top_contacts"
    MONTHLY_SUMMARY = "monthly_summary"
    FIND_FINANCE_SMS = "find_finance_sms"
    COMMUNICATION_SPIKES = "communication_spikes"
    COMPARE_PHONES = "compare_phones"
    GENERAL = "general"


class EvidenceSourceType(StrEnum):
    SQL = "sql"
    NEO4J = "neo4j"
    QDRANT = "qdrant"


@dataclass(frozen=True)
class CopilotAskRequest:
    tenant_id: int
    question: str
    phone_id: int | None = None
    phone_id_b: int | None = None
    lookback_days: int = 30


@dataclass(frozen=True)
class EvidenceRecord:
    """Single cited database record supporting the answer."""

    source_type: EvidenceSourceType
    source_name: str
    record_id: str
    excerpt: str
    metadata: dict[str, str | int | float | None] = field(default_factory=dict)
    citation: str = ""

    def __post_init__(self) -> None:
        if not self.citation:
            object.__setattr__(
                self,
                "citation",
                f"[{self.source_type.value}:{self.source_name}:{self.record_id}]",
            )


@dataclass(frozen=True)
class ClassifiedQuestion:
    intent: CopilotIntent
    confidence: Decimal
    phone_id: int | None
    phone_id_b: int | None
    search_terms: str | None


@dataclass(frozen=True)
class BehavioralPatternItem:
    pattern_type: str
    title_ar: str
    description_ar: str
    confidence_score: Decimal
    source_layer: str
    is_inference: bool = True
    context_type: str | None = None


@dataclass(frozen=True)
class CopilotAnswer:
    question: str
    intent: CopilotIntent
    answer_text: str
    confidence_score: Decimal
    evidence: list[EvidenceRecord]
    evidence_count: int
    generated_at: datetime
    disclaimer: str
    no_data: bool = False
    behavioral_patterns: list[BehavioralPatternItem] = field(default_factory=list)
