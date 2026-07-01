"""AI readiness ORM models — model-agnostic inference storage."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from acip.shared_kernel.infrastructure.database.base import Base
from acip.shared_kernel.infrastructure.database.naming import fk
from acip.shared_kernel.infrastructure.database.types import Nvarchar

INFERENCE_DISCLAIMER = "Analytical inference — not confirmed fact"


class TopicModel(Base):
    """Topic catalog for SMS classification and topic detection."""

    __tablename__ = "Topics"

    topic_id: Mapped[int] = mapped_column("TopicId", Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("Tenants.TenantId"), nullable=False, index=True
    )
    topic_name: Mapped[str] = mapped_column(String(200), nullable=False)
    topic_slug: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    is_system_topic: Mapped[bool] = mapped_column(nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class EntityTypeModel(Base):
    """NER entity type lookup."""

    __tablename__ = "EntityTypes"

    entity_type_id: Mapped[int] = mapped_column("EntityTypeId", SmallInteger, primary_key=True)
    type_code: Mapped[str] = mapped_column("TypeCode", String(30), nullable=False, unique=True)
    type_name: Mapped[str] = mapped_column("TypeName", String(100), nullable=False)
    description: Mapped[str | None] = mapped_column("Description", String(500), nullable=True)


class EntityModel(Base):
    """Named entity registry from NER pipelines."""

    __tablename__ = "Entities"

    entity_id: Mapped[int] = mapped_column("EntityId", BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("Tenants.TenantId"), nullable=False, index=True
    )
    entity_type_id: Mapped[int] = mapped_column(
        "EntityTypeId", SmallInteger, ForeignKey(fk("EntityTypes", "EntityTypeId")), nullable=False
    )
    canonical_value: Mapped[str] = mapped_column(String(500), nullable=False)
    normalized_value: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class SmsTopicModel(Base):
    """SMS-to-topic assignment with AI inference metadata."""

    __tablename__ = "SmsTopics"

    sms_topic_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("Tenants.TenantId"), nullable=False)
    sms_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    sms_sent_date_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    topic_id: Mapped[int] = mapped_column(
        "TopicId", Integer, ForeignKey(fk("Topics", "TopicId")), nullable=False, index=True
    )
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    explanation: Mapped[str] = mapped_column(String(2000), nullable=False)
    supporting_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    inference_disclaimer: Mapped[str] = mapped_column(String(200), nullable=False, default=INFERENCE_DISCLAIMER)
    model_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class SmsEntityModel(Base):
    """SMS-to-entity mention from NER."""

    __tablename__ = "SmsEntities"

    sms_entity_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("Tenants.TenantId"), nullable=False)
    sms_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    sms_sent_date_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    entity_id: Mapped[int] = mapped_column(
        "EntityId", BigInteger, ForeignKey(fk("Entities", "EntityId")), nullable=False, index=True
    )
    mention_text: Mapped[str] = mapped_column(String(500), nullable=False)
    start_offset: Mapped[int] = mapped_column(Integer, nullable=False)
    end_offset: Mapped[int] = mapped_column(Integer, nullable=False)
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    explanation: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    supporting_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    inference_disclaimer: Mapped[str] = mapped_column(String(200), nullable=False, default=INFERENCE_DISCLAIMER)
    model_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class KeywordModel(Base):
    """Extracted keywords from SMS content."""

    __tablename__ = "Keywords"

    keyword_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("Tenants.TenantId"), nullable=False)
    sms_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    keyword_text: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    relevance_score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    model_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class EmbeddingModel(Base):
    """Vector embedding metadata (vectors stored in Qdrant; SQL holds reference)."""

    __tablename__ = "Embeddings"

    embedding_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("Tenants.TenantId"), nullable=False)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)
    source_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    qdrant_point_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    model_provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class SummaryModel(Base):
    """AI-generated summaries (Arabic, English, conversation)."""

    __tablename__ = "Summaries"

    summary_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("Tenants.TenantId"), nullable=False)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)
    source_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    summary_type: Mapped[str] = mapped_column(String(30), nullable=False)
    language_code: Mapped[str] = mapped_column(String(10), nullable=False)
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    explanation: Mapped[str] = mapped_column(String(2000), nullable=False)
    supporting_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    inference_disclaimer: Mapped[str] = mapped_column(String(200), nullable=False, default=INFERENCE_DISCLAIMER)
    model_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class SentimentModel(Base):
    """Sentiment analysis results."""

    __tablename__ = "Sentiment"

    sentiment_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("Tenants.TenantId"), nullable=False)
    sms_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    sentiment_label: Mapped[str] = mapped_column(String(30), nullable=False)
    sentiment_score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    explanation: Mapped[str] = mapped_column(String(2000), nullable=False)
    inference_disclaimer: Mapped[str] = mapped_column(String(200), nullable=False, default=INFERENCE_DISCLAIMER)
    model_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class RiskIndicatorModel(Base):
    """Rule-based and AI-assisted risk indicators."""

    __tablename__ = "RiskIndicators"

    risk_indicator_id: Mapped[int] = mapped_column("RiskIndicatorId", BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column("TenantId", Integer, ForeignKey("Tenants.TenantId"), nullable=False)
    source_type: Mapped[str] = mapped_column("SourceType", String(20), nullable=False)
    source_id: Mapped[int] = mapped_column("SourceId", BigInteger, nullable=False, index=True)
    indicator_type: Mapped[str] = mapped_column("IndicatorType", String(50), nullable=False)
    risk_score: Mapped[Decimal] = mapped_column("RiskScore", Numeric(9, 6), nullable=False, index=True)
    severity: Mapped[str] = mapped_column("Severity", String(20), nullable=False)
    confidence_score: Mapped[Decimal] = mapped_column("ConfidenceScore", Numeric(5, 4), nullable=False)
    explanation: Mapped[str] = mapped_column("Explanation", Nvarchar(2000), nullable=False)
    supporting_evidence: Mapped[str | None] = mapped_column("SupportingEvidence", Nvarchar(None), nullable=True)
    inference_disclaimer: Mapped[str] = mapped_column(
        "InferenceDisclaimer", String(200), nullable=False, default=INFERENCE_DISCLAIMER
    )
    model_version: Mapped[str | None] = mapped_column("ModelVersion", String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class RelationshipPredictionModel(Base):
    """AI relationship strength predictions."""

    __tablename__ = "RelationshipPredictions"

    prediction_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("Tenants.TenantId"), nullable=False)
    phone_a_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("Phones.PhoneId"), nullable=False)
    phone_b_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("Phones.PhoneId"), nullable=False)
    predicted_strength_score: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    explanation: Mapped[str] = mapped_column(String(2000), nullable=False)
    supporting_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    inference_disclaimer: Mapped[str] = mapped_column(String(200), nullable=False, default=INFERENCE_DISCLAIMER)
    model_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class ConfidenceScoreModel(Base):
    """Standalone confidence score records linked to any inference."""

    __tablename__ = "ConfidenceScores"

    confidence_score_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("Tenants.TenantId"), nullable=False)
    inference_type: Mapped[str] = mapped_column(String(50), nullable=False)
    inference_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    explanation: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class AIModelExecutionModel(Base):
    """Tracks each AI model invocation for observability."""

    __tablename__ = "AIModelExecution"

    execution_id: Mapped[int] = mapped_column("ExecutionId", BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("Tenants.TenantId"), nullable=False)
    execution_uuid: Mapped[UUID] = mapped_column(Uuid, nullable=False, unique=True, default=uuid4)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    task_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    input_token_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_token_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class PromptHistoryModel(Base):
    """Prompt templates and rendered prompts for reproducibility."""

    __tablename__ = "PromptHistory"

    prompt_history_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    execution_id: Mapped[int] = mapped_column(
        "ExecutionId", BigInteger, ForeignKey(fk("AIModelExecution", "ExecutionId")), nullable=False, index=True
    )
    prompt_template: Mapped[str | None] = mapped_column(Text, nullable=True)
    rendered_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class InferenceLogModel(Base):
    """Detailed inference output log for debugging and audit."""

    __tablename__ = "InferenceLogs"

    inference_log_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    execution_id: Mapped[int] = mapped_column(
        "ExecutionId", BigInteger, ForeignKey(fk("AIModelExecution", "ExecutionId")), nullable=False, index=True
    )
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("Tenants.TenantId"), nullable=False)
    inference_type: Mapped[str] = mapped_column(String(50), nullable=False)
    raw_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    parsed_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )
