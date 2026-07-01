"""SMS intelligence DTOs."""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class InferenceItem:
    """Single AI inference with mandatory confidence and explanation."""

    inference_type: str
    value: str
    confidence_score: Decimal
    explanation: str
    inference_disclaimer: str
    supporting_evidence: str | None = None
    model_version: str | None = None


@dataclass(frozen=True)
class EntityMention:
    entity_type: str
    mention_text: str
    start_offset: int
    end_offset: int
    confidence_score: Decimal
    explanation: str | None
    inference_disclaimer: str


@dataclass(frozen=True)
class KeywordItem:
    keyword_text: str
    relevance_score: Decimal
    confidence_score: Decimal


@dataclass(frozen=True)
class TopicItem:
    topic_slug: str
    topic_name: str
    confidence_score: Decimal
    explanation: str
    inference_disclaimer: str


@dataclass(frozen=True)
class RiskIndicatorItem:
    indicator_type: str
    severity: str
    risk_score: Decimal
    confidence_score: Decimal
    explanation: str
    inference_disclaimer: str


@dataclass(frozen=True)
class SummaryItem:
    summary_type: str
    language_code: str
    summary_text: str
    confidence_score: Decimal
    explanation: str
    inference_disclaimer: str


@dataclass(frozen=True)
class SentimentItem:
    sentiment_label: str
    sentiment_score: Decimal
    confidence_score: Decimal
    explanation: str
    inference_disclaimer: str


@dataclass(frozen=True)
class SmsIntelligenceResult:
    """Complete per-SMS intelligence output."""

    sms_id: int
    tenant_id: int
    language_code: str | None
    language_inference: InferenceItem | None
    classification: InferenceItem | None
    topics: list[TopicItem]
    entities: list[EntityMention]
    keywords: list[KeywordItem]
    sentiment: SentimentItem | None
    summaries: list[SummaryItem]
    risk_indicators: list[RiskIndicatorItem]
    embedding_point_id: str | None
    processed_at: datetime


@dataclass(frozen=True)
class SmsBatchProcessRequest:
    tenant_id: int
    sms_ids: list[int] | None = None
    import_batch_id: int | None = None
    limit: int = 500


@dataclass(frozen=True)
class SmsBatchProcessResult:
    tenant_id: int
    processed_count: int
    failed_count: int
    skipped_count: int
    execution_ids: list[int] = field(default_factory=list)


@dataclass(frozen=True)
class SemanticSearchHit:
    sms_id: int
    score: float
    snippet: str | None
    confidence_score: Decimal
    explanation: str
    inference_disclaimer: str
    sender_number: str | None = None
    recipient_number: str | None = None
    sent_at: datetime | None = None
    message_body: str | None = None


@dataclass(frozen=True)
class SemanticSearchCluster:
    cluster_label: str
    final_confidence: Decimal
    hits: list[SemanticSearchHit]
    context_type: str = "casual"


@dataclass(frozen=True)
class SemanticSearchResult:
    query: str
    hits: list[SemanticSearchHit]
    clusters: list[SemanticSearchCluster]
    inference_disclaimer: str


@dataclass(frozen=True)
class RelationshipPredictionItem:
    phone_a_id: int
    phone_b_id: int
    predicted_strength_score: Decimal
    confidence_score: Decimal
    explanation: str
    inference_disclaimer: str


@dataclass(frozen=True)
class ConversationIntelligence:
    conversation_id: str
    tenant_id: int
    message_count: int
    summaries: list[SummaryItem]
    relationship_predictions: list[RelationshipPredictionItem]
    inference_disclaimer: str
