"""Intelligence API schemas — all responses carry inference disclaimers."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from acip.shared_kernel.infrastructure.database.models.ai import INFERENCE_DISCLAIMER

INFERENCE_NOTICE = (
    "All AI outputs are analytical inferences with confidence scores — not confirmed facts."
)


class InferenceSchema(BaseModel):
    inference_type: str
    value: str
    confidence_score: Decimal
    explanation: str
    inference_disclaimer: str = INFERENCE_DISCLAIMER
    supporting_evidence: str | None = None
    model_version: str | None = None


class EntityMentionSchema(BaseModel):
    entity_type: str
    mention_text: str
    start_offset: int
    end_offset: int
    confidence_score: Decimal
    explanation: str | None = None
    inference_disclaimer: str = INFERENCE_DISCLAIMER


class KeywordSchema(BaseModel):
    keyword_text: str
    relevance_score: Decimal
    confidence_score: Decimal


class TopicSchema(BaseModel):
    topic_slug: str
    topic_name: str
    confidence_score: Decimal
    explanation: str
    inference_disclaimer: str = INFERENCE_DISCLAIMER


class RiskIndicatorSchema(BaseModel):
    indicator_type: str
    severity: str
    risk_score: Decimal
    confidence_score: Decimal
    explanation: str
    inference_disclaimer: str = INFERENCE_DISCLAIMER


class SummarySchema(BaseModel):
    summary_type: str
    language_code: str
    summary_text: str
    confidence_score: Decimal
    explanation: str
    inference_disclaimer: str = INFERENCE_DISCLAIMER


class SentimentSchema(BaseModel):
    sentiment_label: str
    sentiment_score: Decimal
    confidence_score: Decimal
    explanation: str
    inference_disclaimer: str = INFERENCE_DISCLAIMER


class SmsIntelligenceSchema(BaseModel):
    sms_id: int
    tenant_id: int
    language_code: str | None = None
    language_inference: InferenceSchema | None = None
    classification: InferenceSchema | None = None
    topics: list[TopicSchema]
    entities: list[EntityMentionSchema]
    keywords: list[KeywordSchema]
    sentiment: SentimentSchema | None = None
    summaries: list[SummarySchema]
    risk_indicators: list[RiskIndicatorSchema]
    embedding_point_id: str | None = None
    processed_at: datetime
    notice: str = Field(default=INFERENCE_NOTICE)


class SemanticSearchHitSchema(BaseModel):
    sms_id: int
    score: float
    snippet: str | None = None
    confidence_score: Decimal
    explanation: str
    inference_disclaimer: str = INFERENCE_DISCLAIMER
    sender_number: str | None = None
    recipient_number: str | None = None
    sent_at: datetime | None = None
    message_body: str | None = None


class SemanticSearchClusterSchema(BaseModel):
    cluster_label: str
    final_confidence: Decimal
    hits: list[SemanticSearchHitSchema]
    context_type: str = "casual"


class SemanticSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=20, ge=1, le=100)


class SemanticSearchResponse(BaseModel):
    query: str
    hits: list[SemanticSearchHitSchema]
    clusters: list[SemanticSearchClusterSchema] = Field(default_factory=list)
    inference_disclaimer: str = INFERENCE_DISCLAIMER
    notice: str = Field(default=INFERENCE_NOTICE)


class ProcessSmsRequest(BaseModel):
    sms_ids: list[int] | None = None
    import_batch_id: int | None = None
    limit: int = Field(default=500, ge=1, le=5000)


class ProcessSmsResponse(BaseModel):
    tenant_id: int
    celery_task_id: str
    message: str = "SMS intelligence processing enqueued"


class RelationshipPredictionSchema(BaseModel):
    phone_a_id: int
    phone_b_id: int
    predicted_strength_score: Decimal
    confidence_score: Decimal
    explanation: str
    inference_disclaimer: str = INFERENCE_DISCLAIMER


class ConversationIntelligenceSchema(BaseModel):
    conversation_id: str
    tenant_id: int
    message_count: int
    summaries: list[SummarySchema]
    relationship_predictions: list[RelationshipPredictionSchema]
    inference_disclaimer: str = INFERENCE_DISCLAIMER
    notice: str = Field(default=INFERENCE_NOTICE)
