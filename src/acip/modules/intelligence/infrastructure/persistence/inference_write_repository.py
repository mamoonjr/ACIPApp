"""Sync SQL repository for writing AI inference outputs."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from acip.modules.intelligence.application.dtos.intelligence_dtos import (
    ConversationIntelligence,
    SmsIntelligenceResult,
)
from acip.modules.intelligence.application.ports.intelligence_ports import IInferenceWriteRepository
from acip.shared_kernel.infrastructure.database.models.ai import (
    AIModelExecutionModel,
    ConfidenceScoreModel,
    EmbeddingModel,
    EntityModel,
    InferenceLogModel,
    KeywordModel,
    RiskIndicatorModel,
    RelationshipPredictionModel,
    SentimentModel,
    SmsEntityModel,
    SmsTopicModel,
    SummaryModel,
    TopicModel,
)
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel

MODEL_VERSION = "heuristic-v1"
PROVIDER = "acip-heuristic"


class InferenceWriteRepository(IInferenceWriteRepository):
    """Persist SMS intelligence results to SQL Server."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._topic_cache: dict[tuple[int, str], int] = {}

    def begin_execution(self, tenant_id: int) -> int:
        now = datetime.now(timezone.utc)
        execution = AIModelExecutionModel(
            tenant_id=tenant_id,
            execution_uuid=uuid4(),
            provider=PROVIDER,
            model_name=MODEL_VERSION,
            task_type="sms_intelligence",
            status="completed",
            latency_ms=0,
            started_at=now,
            completed_at=now,
        )
        self._session.add(execution)
        self._session.flush()
        return execution.execution_id

    def get_unprocessed_sms_ids(
        self,
        tenant_id: int,
        *,
        sms_ids: list[int] | None = None,
        import_batch_id: int | None = None,
        limit: int = 500,
    ) -> list[tuple[int, str | None, datetime, int, int, str | None]]:
        sql = """
            SELECT TOP (:limit)
                s.SmsId, s.MessageBody, s.SentDateTime,
                s.SenderPhoneId, s.RecipientPhoneId, s.ConversationId
            FROM Sms s
            WHERE s.TenantId = :tenant_id
              AND s.MessageBody IS NOT NULL
              AND NOT EXISTS (
                  SELECT 1 FROM Sentiment sent WHERE sent.SmsId = s.SmsId AND sent.TenantId = s.TenantId
              )
        """
        params: dict = {"tenant_id": tenant_id, "limit": limit}
        if sms_ids:
            placeholders = ", ".join(f":sid{i}" for i in range(len(sms_ids)))
            sql += f" AND s.SmsId IN ({placeholders})"
            for i, sid in enumerate(sms_ids):
                params[f"sid{i}"] = sid
        if import_batch_id is not None:
            sql += " AND s.ImportBatchId = :import_batch_id"
            params["import_batch_id"] = import_batch_id

        rows = self._session.execute(text(sql), params).all()
        return [(r[0], r[1], r[2], r[3], r[4], r[5]) for r in rows]

    def get_conversation_messages(
        self, tenant_id: int, conversation_id: str
    ) -> list[tuple[str | None, str, int, int]]:
        stmt = (
            select(
                SmsModel.message_body,
                SmsModel.message_direction,
                SmsModel.sender_phone_id,
                SmsModel.recipient_phone_id,
            )
            .where(
                SmsModel.tenant_id == tenant_id,
                SmsModel.conversation_id == conversation_id,
            )
            .order_by(SmsModel.sent_date_time)
        )
        return [(r[0], r[1], r[2], r[3]) for r in self._session.execute(stmt).all()]

    def get_conversation_phone_pairs(
        self, tenant_id: int, conversation_id: str
    ) -> list[tuple[int, int, int, bool, int]]:
        sql = text(
            """
            SELECT
                CASE WHEN s.SenderPhoneId < s.RecipientPhoneId THEN s.SenderPhoneId ELSE s.RecipientPhoneId END AS PhoneA,
                CASE WHEN s.SenderPhoneId < s.RecipientPhoneId THEN s.RecipientPhoneId ELSE s.SenderPhoneId END AS PhoneB,
                COUNT(*) AS MsgCount,
                CASE WHEN SUM(CASE WHEN s.MessageDirection IN ('INBOUND', 'IN') THEN 1 ELSE 0 END) > 0
                     AND SUM(CASE WHEN s.MessageDirection IN ('OUTBOUND', 'OUT') THEN 1 ELSE 0 END) > 0
                THEN 1 ELSE 0 END AS Mutual,
                COUNT(DISTINCT CAST(s.SentDateTime AS DATE)) AS UniqueDays
            FROM Sms s
            WHERE s.TenantId = :tenant_id AND s.ConversationId = :conversation_id
            GROUP BY
                CASE WHEN s.SenderPhoneId < s.RecipientPhoneId THEN s.SenderPhoneId ELSE s.RecipientPhoneId END,
                CASE WHEN s.SenderPhoneId < s.RecipientPhoneId THEN s.RecipientPhoneId ELSE s.SenderPhoneId END
            """
        )
        rows = self._session.execute(
            sql, {"tenant_id": tenant_id, "conversation_id": conversation_id}
        ).all()
        return [(int(r[0]), int(r[1]), int(r[2]), bool(r[3]), int(r[4])) for r in rows]

    def save_sms_intelligence(self, result: SmsIntelligenceResult, execution_id: int) -> None:
        sms_row = self._session.get(SmsModel, result.sms_id)
        sent_at = sms_row.sent_date_time if sms_row else result.processed_at

        if result.language_code and sms_row:
            sms_row.language_code = result.language_code

        if result.language_inference:
            self._log_inference(execution_id, result.tenant_id, result.language_inference)
            self._save_confidence(
                result.tenant_id,
                "language_detection",
                result.sms_id,
                result.language_inference.confidence_score,
                result.language_inference.explanation,
            )

        if result.classification:
            topic_id = self._ensure_topic(result.tenant_id, f"class:{result.classification.value}")
            self._session.add(
                SmsTopicModel(
                    tenant_id=result.tenant_id,
                    sms_id=result.sms_id,
                    sms_sent_date_time=sent_at,
                    topic_id=topic_id,
                    confidence_score=result.classification.confidence_score,
                    explanation=result.classification.explanation,
                    supporting_evidence=result.classification.supporting_evidence,
                    model_version=MODEL_VERSION,
                )
            )

        for topic in result.topics:
            topic_id = self._ensure_topic(result.tenant_id, f"topic:{topic.topic_slug}")
            self._session.add(
                SmsTopicModel(
                    tenant_id=result.tenant_id,
                    sms_id=result.sms_id,
                    sms_sent_date_time=sent_at,
                    topic_id=topic_id,
                    confidence_score=topic.confidence_score,
                    explanation=topic.explanation,
                    model_version=MODEL_VERSION,
                )
            )

        for entity in result.entities:
            entity_id = self._ensure_entity(
                result.tenant_id,
                entity.entity_type,
                entity.mention_text,
            )
            self._session.add(
                SmsEntityModel(
                    tenant_id=result.tenant_id,
                    sms_id=result.sms_id,
                    sms_sent_date_time=sent_at,
                    entity_id=entity_id,
                    mention_text=entity.mention_text,
                    start_offset=entity.start_offset,
                    end_offset=entity.end_offset,
                    confidence_score=entity.confidence_score,
                    explanation=entity.explanation,
                    model_version=MODEL_VERSION,
                )
            )

        for kw in result.keywords:
            self._session.add(
                KeywordModel(
                    tenant_id=result.tenant_id,
                    sms_id=result.sms_id,
                    keyword_text=kw.keyword_text,
                    relevance_score=kw.relevance_score,
                    confidence_score=kw.confidence_score,
                    model_version=MODEL_VERSION,
                )
            )

        if result.sentiment:
            self._session.add(
                SentimentModel(
                    tenant_id=result.tenant_id,
                    sms_id=result.sms_id,
                    sentiment_label=result.sentiment.sentiment_label,
                    sentiment_score=result.sentiment.sentiment_score,
                    confidence_score=result.sentiment.confidence_score,
                    explanation=result.sentiment.explanation,
                    model_version=MODEL_VERSION,
                )
            )

        for summary in result.summaries:
            self._session.add(
                SummaryModel(
                    tenant_id=result.tenant_id,
                    source_type="sms",
                    source_id=result.sms_id,
                    summary_type=summary.summary_type,
                    language_code=summary.language_code,
                    summary_text=summary.summary_text,
                    confidence_score=summary.confidence_score,
                    explanation=summary.explanation,
                    model_version=MODEL_VERSION,
                )
            )

        for risk in result.risk_indicators:
            self._session.add(
                RiskIndicatorModel(
                    tenant_id=result.tenant_id,
                    source_type="sms",
                    source_id=result.sms_id,
                    indicator_type=risk.indicator_type,
                    risk_score=risk.risk_score,
                    severity=risk.severity,
                    confidence_score=risk.confidence_score,
                    explanation=risk.explanation,
                    model_version=MODEL_VERSION,
                )
            )

        if result.embedding_point_id:
            self._session.add(
                EmbeddingModel(
                    tenant_id=result.tenant_id,
                    source_type="sms",
                    source_id=result.sms_id,
                    qdrant_point_id=result.embedding_point_id,
                    model_provider=PROVIDER,
                    model_name=MODEL_VERSION,
                    dimension=384,
                )
            )

        self._session.flush()

    def save_conversation_intelligence(
        self, result: ConversationIntelligence, execution_id: int
    ) -> None:
        conv_hash = abs(hash(result.conversation_id)) % (10**15)
        for summary in result.summaries:
            self._session.add(
                SummaryModel(
                    tenant_id=result.tenant_id,
                    source_type="conversation",
                    source_id=conv_hash,
                    summary_type=summary.summary_type,
                    language_code=summary.language_code,
                    summary_text=summary.summary_text,
                    confidence_score=summary.confidence_score,
                    explanation=summary.explanation,
                    model_version=MODEL_VERSION,
                )
            )

        for pred in result.relationship_predictions:
            self._session.add(
                RelationshipPredictionModel(
                    tenant_id=result.tenant_id,
                    phone_a_id=pred.phone_a_id,
                    phone_b_id=pred.phone_b_id,
                    predicted_strength_score=pred.predicted_strength_score,
                    confidence_score=pred.confidence_score,
                    explanation=pred.explanation,
                    model_version=MODEL_VERSION,
                )
            )
        self._session.flush()

    def _ensure_topic(self, tenant_id: int, slug: str) -> int:
        key = (tenant_id, slug)
        if key in self._topic_cache:
            return self._topic_cache[key]
        existing = self._session.scalar(
            select(TopicModel.topic_id).where(
                TopicModel.tenant_id == tenant_id,
                TopicModel.topic_slug == slug,
            )
        )
        if existing:
            self._topic_cache[key] = existing
            return existing
        name = slug.split(":", 1)[-1].replace("_", " ").title()
        topic = TopicModel(
            tenant_id=tenant_id,
            topic_name=name,
            topic_slug=slug,
            is_system_topic=True,
        )
        self._session.add(topic)
        self._session.flush()
        self._topic_cache[key] = topic.topic_id
        return topic.topic_id

    def _ensure_entity(self, tenant_id: int, entity_type: str, mention: str) -> int:
        normalized = mention.strip().lower()
        type_id = self._entity_type_id(entity_type)
        existing = self._session.scalar(
            select(EntityModel.entity_id).where(
                EntityModel.tenant_id == tenant_id,
                EntityModel.entity_type_id == type_id,
                EntityModel.normalized_value == normalized,
            )
        )
        if existing:
            return existing
        entity = EntityModel(
            tenant_id=tenant_id,
            entity_type_id=type_id,
            canonical_value=mention,
            normalized_value=normalized,
        )
        self._session.add(entity)
        self._session.flush()
        return entity.entity_id

    def _entity_type_id(self, type_code: str) -> int:
        mapping = {"PHONE": 1, "EMAIL": 2, "MONEY": 3, "DATE": 4, "PERSON": 5, "ORG": 6, "LOCATION": 7}
        return mapping.get(type_code, 5)

    def _log_inference(self, execution_id: int, tenant_id: int, inference) -> None:
        self._session.add(
            InferenceLogModel(
                execution_id=execution_id,
                tenant_id=tenant_id,
                inference_type=inference.inference_type,
                parsed_output=inference.value,
                confidence_score=inference.confidence_score,
            )
        )

    def _save_confidence(
        self,
        tenant_id: int,
        inference_type: str,
        inference_id: int,
        score: Decimal,
        explanation: str,
    ) -> None:
        self._session.add(
            ConfidenceScoreModel(
                tenant_id=tenant_id,
                inference_type=inference_type,
                inference_id=inference_id,
                score=score,
                explanation=explanation,
            )
        )
