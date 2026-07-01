"""Async read repository for SMS intelligence results."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from acip.modules.intelligence.application.dtos.intelligence_dtos import (
    ConversationIntelligence,
    EntityMention,
    InferenceItem,
    KeywordItem,
    RelationshipPredictionItem,
    RiskIndicatorItem,
    SentimentItem,
    SmsIntelligenceResult,
    SummaryItem,
    TopicItem,
)
from acip.modules.intelligence.application.ports.intelligence_ports import IInferenceReadRepository
from acip.shared_kernel.infrastructure.database.models.ai import (
    EmbeddingModel,
    INFERENCE_DISCLAIMER,
    KeywordModel,
    RelationshipPredictionModel,
    RiskIndicatorModel,
    SentimentModel,
    SmsEntityModel,
    SmsTopicModel,
    SummaryModel,
    TopicModel,
)
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel


class AsyncInferenceReadRepository(IInferenceReadRepository):
    """Load persisted SMS intelligence for API responses."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_sms_intelligence(self, tenant_id: int, sms_id: int) -> SmsIntelligenceResult | None:
        sms = await self._session.get(SmsModel, sms_id)
        if sms is None or sms.tenant_id != tenant_id:
            return None

        sentiment = await self._session.scalar(
            select(SentimentModel).where(
                SentimentModel.tenant_id == tenant_id,
                SentimentModel.sms_id == sms_id,
            )
        )
        if sentiment is None:
            return None

        topics = await self._load_topics(tenant_id, sms_id)
        entities = await self._load_entities(tenant_id, sms_id)
        keywords = await self._load_keywords(tenant_id, sms_id)
        summaries = await self._load_summaries(tenant_id, "sms", sms_id)
        risks = await self._load_risks(tenant_id, sms_id)
        embedding = await self._session.scalar(
            select(EmbeddingModel.qdrant_point_id).where(
                EmbeddingModel.tenant_id == tenant_id,
                EmbeddingModel.source_type == "sms",
                EmbeddingModel.source_id == sms_id,
            )
        )

        classification = next(
            (t for t in topics if t.topic_slug.startswith("class:")),
            None,
        )
        topic_items = [t for t in topics if t.topic_slug.startswith("topic:")]

        return SmsIntelligenceResult(
            sms_id=sms_id,
            tenant_id=tenant_id,
            language_code=sms.language_code,
            language_inference=InferenceItem(
                inference_type="language_detection",
                value=sms.language_code or "unknown",
                confidence_score=sentiment.confidence_score,
                explanation="Language stored on SMS record from intelligence pipeline",
                inference_disclaimer=INFERENCE_DISCLAIMER,
            )
            if sms.language_code
            else None,
            classification=InferenceItem(
                inference_type="classification",
                value=classification.topic_slug.replace("class:", "") if classification else "general",
                confidence_score=classification.confidence_score if classification else sentiment.confidence_score,
                explanation=classification.explanation if classification else "No classification stored",
                inference_disclaimer=INFERENCE_DISCLAIMER,
            )
            if classification
            else None,
            topics=topic_items,
            entities=entities,
            keywords=keywords,
            sentiment=SentimentItem(
                sentiment_label=sentiment.sentiment_label,
                sentiment_score=sentiment.sentiment_score,
                confidence_score=sentiment.confidence_score,
                explanation=sentiment.explanation,
                inference_disclaimer=sentiment.inference_disclaimer,
            ),
            summaries=summaries,
            risk_indicators=risks,
            embedding_point_id=embedding,
            processed_at=datetime.now(timezone.utc),
        )

    async def get_conversation_intelligence(
        self, tenant_id: int, conversation_id: str
    ) -> ConversationIntelligence | None:
        conv_hash = abs(hash(conversation_id)) % (10**15)
        summaries = await self._load_summaries(tenant_id, "conversation", conv_hash)
        if not summaries:
            return None

        msg_count = await self._session.scalar(
            select(SmsModel.sms_id)
            .where(SmsModel.tenant_id == tenant_id, SmsModel.conversation_id == conversation_id)
            .limit(1)
        )
        if msg_count is None:
            return None

        total = len(
            (
                await self._session.scalars(
                    select(SmsModel.sms_id).where(
                        SmsModel.tenant_id == tenant_id,
                        SmsModel.conversation_id == conversation_id,
                    )
                )
            ).all()
        )

        preds = (
            await self._session.scalars(
                select(RelationshipPredictionModel)
                .where(RelationshipPredictionModel.tenant_id == tenant_id)
                .order_by(RelationshipPredictionModel.created_at.desc())
                .limit(10)
            )
        ).all()

        return ConversationIntelligence(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            message_count=total,
            summaries=summaries,
            relationship_predictions=[
                RelationshipPredictionItem(
                    phone_a_id=p.phone_a_id,
                    phone_b_id=p.phone_b_id,
                    predicted_strength_score=p.predicted_strength_score,
                    confidence_score=p.confidence_score,
                    explanation=p.explanation,
                    inference_disclaimer=p.inference_disclaimer,
                )
                for p in preds
            ],
            inference_disclaimer=INFERENCE_DISCLAIMER,
        )

    async def _load_topics(self, tenant_id: int, sms_id: int) -> list[TopicItem]:
        stmt = (
            select(SmsTopicModel, TopicModel)
            .join(TopicModel, SmsTopicModel.topic_id == TopicModel.topic_id)
            .where(SmsTopicModel.tenant_id == tenant_id, SmsTopicModel.sms_id == sms_id)
        )
        rows = (await self._session.execute(stmt)).all()
        return [
            TopicItem(
                topic_slug=topic.topic_slug,
                topic_name=topic.topic_name,
                confidence_score=st.confidence_score,
                explanation=st.explanation,
                inference_disclaimer=st.inference_disclaimer,
            )
            for st, topic in rows
        ]

    async def _load_entities(self, tenant_id: int, sms_id: int) -> list[EntityMention]:
        rows = (
            await self._session.scalars(
                select(SmsEntityModel).where(
                    SmsEntityModel.tenant_id == tenant_id,
                    SmsEntityModel.sms_id == sms_id,
                )
            )
        ).all()
        return [
            EntityMention(
                entity_type="ENTITY",
                mention_text=e.mention_text,
                start_offset=e.start_offset,
                end_offset=e.end_offset,
                confidence_score=e.confidence_score,
                explanation=e.explanation,
                inference_disclaimer=e.inference_disclaimer,
            )
            for e in rows
        ]

    async def _load_keywords(self, tenant_id: int, sms_id: int) -> list[KeywordItem]:
        rows = (
            await self._session.scalars(
                select(KeywordModel).where(
                    KeywordModel.tenant_id == tenant_id,
                    KeywordModel.sms_id == sms_id,
                )
            )
        ).all()
        return [
            KeywordItem(
                keyword_text=k.keyword_text,
                relevance_score=k.relevance_score,
                confidence_score=k.confidence_score,
            )
            for k in rows
        ]

    async def _load_summaries(
        self, tenant_id: int, source_type: str, source_id: int
    ) -> list[SummaryItem]:
        rows = (
            await self._session.scalars(
                select(SummaryModel).where(
                    SummaryModel.tenant_id == tenant_id,
                    SummaryModel.source_type == source_type,
                    SummaryModel.source_id == source_id,
                )
            )
        ).all()
        return [
            SummaryItem(
                summary_type=s.summary_type,
                language_code=s.language_code,
                summary_text=s.summary_text,
                confidence_score=s.confidence_score,
                explanation=s.explanation,
                inference_disclaimer=s.inference_disclaimer,
            )
            for s in rows
        ]

    async def _load_risks(self, tenant_id: int, sms_id: int) -> list[RiskIndicatorItem]:
        rows = (
            await self._session.scalars(
                select(RiskIndicatorModel).where(
                    RiskIndicatorModel.tenant_id == tenant_id,
                    RiskIndicatorModel.source_type == "sms",
                    RiskIndicatorModel.source_id == sms_id,
                )
            )
        ).all()
        return [
            RiskIndicatorItem(
                indicator_type=r.indicator_type,
                severity=r.severity,
                risk_score=r.risk_score,
                confidence_score=r.confidence_score,
                explanation=r.explanation,
                inference_disclaimer=r.inference_disclaimer,
            )
            for r in rows
        ]
