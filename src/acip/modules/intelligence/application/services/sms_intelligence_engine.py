"""SMS Intelligence Engine — orchestrates NLP pipeline and persistence."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from acip.modules.intelligence.application.dtos.intelligence_dtos import (
    ConversationIntelligence,
    EntityMention,
    InferenceItem,
    KeywordItem,
    RelationshipPredictionItem,
    RiskIndicatorItem,
    SentimentItem,
    SmsBatchProcessRequest,
    SmsBatchProcessResult,
    SmsIntelligenceResult,
    SummaryItem,
    TopicItem,
)
from acip.modules.intelligence.application.ports.intelligence_ports import (
    IEmbeddingStore,
    IInferenceWriteRepository,
)
from acip.modules.intelligence.domain.services.embedding import DEFAULT_DIMENSION, embed_text
from acip.modules.intelligence.domain.services.nlp_heuristics import (
    analyze_sentiment,
    classify_message,
    detect_language,
    detect_risk_indicators,
    detect_topics,
    extract_entities,
    extract_keywords,
    sentiment_numeric,
)
from acip.modules.intelligence.domain.services.relationship_predictor import (
    aggregate_sentiment,
    predict_relationship_strength,
)
from acip.modules.intelligence.domain.services.summarization import (
    summarize_conversation,
    summarize_sms,
    translate_summary,
)
from acip.shared_kernel.infrastructure.database.models.ai import INFERENCE_DISCLAIMER
from acip.shared_kernel.infrastructure.logging import get_logger

logger = get_logger(__name__)

MODEL_VERSION = "heuristic-v1"
PROVIDER = "acip-heuristic"


class SmsIntelligenceEngine:
    """Production SMS intelligence processing pipeline."""

    def __init__(
        self,
        write_repo: IInferenceWriteRepository,
        embedding_store: IEmbeddingStore | None = None,
        embedding_dimension: int = DEFAULT_DIMENSION,
    ) -> None:
        self._write_repo = write_repo
        self._embedding_store = embedding_store
        self._dimension = embedding_dimension
        if self._embedding_store is not None:
            self._embedding_store.ensure_collection(self._dimension)

    def process_batch(self, request: SmsBatchProcessRequest) -> SmsBatchProcessResult:
        """Process a batch of SMS records through the intelligence pipeline."""
        rows = self._write_repo.get_unprocessed_sms_ids(
            request.tenant_id,
            sms_ids=request.sms_ids,
            import_batch_id=request.import_batch_id,
            limit=request.limit,
        )
        processed = 0
        failed = 0
        skipped = 0
        execution_ids: list[int] = []

        for sms_id, body, sent_at, sender_id, recipient_id, conversation_id in rows:
            if not body or not body.strip():
                skipped += 1
                continue
            try:
                execution_id = self._write_repo.begin_execution(request.tenant_id)
                result = self._analyze_sms(
                    tenant_id=request.tenant_id,
                    sms_id=sms_id,
                    body=body,
                    sent_at=sent_at,
                )
                self._write_repo.save_sms_intelligence(result, execution_id)
                execution_ids.append(execution_id)
                processed += 1

                if conversation_id:
                    self._process_conversation_thread(
                        request.tenant_id,
                        conversation_id,
                        execution_id,
                    )
            except Exception:
                logger.exception("sms_intelligence_failed", sms_id=sms_id)
                failed += 1

        return SmsBatchProcessResult(
            tenant_id=request.tenant_id,
            processed_count=processed,
            failed_count=failed,
            skipped_count=skipped,
            execution_ids=execution_ids,
        )

    def _analyze_sms(
        self,
        *,
        tenant_id: int,
        sms_id: int,
        body: str,
        sent_at: datetime,
    ) -> SmsIntelligenceResult:
        lang_result = detect_language(body)
        language = lang_result.value if lang_result.value in ("ar", "en") else "en"

        class_result = classify_message(body, language)
        topic_results = detect_topics(body)
        entities_raw = extract_entities(body)
        keywords_raw = extract_keywords(body, language)
        sentiment_result = analyze_sentiment(body, language)
        risk_raw = detect_risk_indicators(body)

        source_summary = summarize_sms(body, language)
        ar_summary = translate_summary(source_summary, "ar")
        en_summary = translate_summary(source_summary, "en")

        point_id: str | None = None
        if self._embedding_store is not None:
            vector = embed_text(body, self._dimension)
            point_id = str(uuid4())
            self._embedding_store.upsert_sms_embedding(
                tenant_id,
                sms_id,
                vector,
                {
                    "point_id": point_id,
                    "sms_id": sms_id,
                    "tenant_id": tenant_id,
                    "language": language,
                    "snippet": body[:200],
                },
            )

        return SmsIntelligenceResult(
            sms_id=sms_id,
            tenant_id=tenant_id,
            language_code=language,
            language_inference=self._to_inference("language_detection", lang_result),
            classification=self._to_inference("classification", class_result),
            topics=[
                TopicItem(
                    topic_slug=tr.value,
                    topic_name=tr.value.replace("_", " ").title(),
                    confidence_score=tr.confidence_score,
                    explanation=tr.explanation,
                    inference_disclaimer=tr.inference_disclaimer,
                )
                for tr in topic_results
            ],
            entities=[
                EntityMention(
                    entity_type=etype,
                    mention_text=mention,
                    start_offset=start,
                    end_offset=end,
                    confidence_score=conf,
                    explanation=f"Pattern-based NER detected {etype}",
                    inference_disclaimer=INFERENCE_DISCLAIMER,
                )
                for etype, mention, start, end, conf in entities_raw
            ],
            keywords=[
                KeywordItem(keyword_text=kw, relevance_score=rel, confidence_score=conf)
                for kw, rel, conf in keywords_raw
            ],
            sentiment=SentimentItem(
                sentiment_label=sentiment_result.value,
                sentiment_score=sentiment_numeric(sentiment_result.value),
                confidence_score=sentiment_result.confidence_score,
                explanation=sentiment_result.explanation,
                inference_disclaimer=sentiment_result.inference_disclaimer,
            ),
            summaries=[
                SummaryItem(
                    summary_type="arabic_summary",
                    language_code="ar",
                    summary_text=ar_summary.value,
                    confidence_score=ar_summary.confidence_score,
                    explanation=ar_summary.explanation,
                    inference_disclaimer=ar_summary.inference_disclaimer,
                ),
                SummaryItem(
                    summary_type="english_summary",
                    language_code="en",
                    summary_text=en_summary.value,
                    confidence_score=en_summary.confidence_score,
                    explanation=en_summary.explanation,
                    inference_disclaimer=en_summary.inference_disclaimer,
                ),
            ],
            risk_indicators=[
                RiskIndicatorItem(
                    indicator_type=itype,
                    severity=severity,
                    risk_score=risk,
                    confidence_score=conf,
                    explanation=expl,
                    inference_disclaimer=INFERENCE_DISCLAIMER,
                )
                for itype, severity, risk, conf, expl in risk_raw
            ],
            embedding_point_id=point_id,
            processed_at=datetime.now(timezone.utc),
        )

    def _process_conversation_thread(
        self,
        tenant_id: int,
        conversation_id: str,
        execution_id: int,
    ) -> None:
        messages = self._write_repo.get_conversation_messages(tenant_id, conversation_id)
        if len(messages) < 2:
            return

        bodies = [(body, direction) for body, direction, _, _ in messages if body]
        primary_lang = detect_language(bodies[0][0]).value
        language = primary_lang if primary_lang in ("ar", "en") else "en"

        conv_summary = summarize_conversation(bodies, language)
        ar_conv = translate_summary(conv_summary, "ar")
        en_conv = translate_summary(conv_summary, "en")

        sentiments = [
            analyze_sentiment(body, language).value for body, _ in bodies if body
        ]
        pairs = self._write_repo.get_conversation_phone_pairs(tenant_id, conversation_id)
        predictions: list[RelationshipPredictionItem] = []
        for phone_a, phone_b, msg_count, mutual, unique_days in pairs:
            pred = predict_relationship_strength(
                msg_count,
                mutual,
                aggregate_sentiment(sentiments),
                unique_days,
            )
            predictions.append(
                RelationshipPredictionItem(
                    phone_a_id=phone_a,
                    phone_b_id=phone_b,
                    predicted_strength_score=Decimal(pred.value),
                    confidence_score=pred.confidence_score,
                    explanation=pred.explanation,
                    inference_disclaimer=pred.inference_disclaimer,
                )
            )

        conv_intel = ConversationIntelligence(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            message_count=len(messages),
            summaries=[
                SummaryItem(
                    summary_type="conversation_summary",
                    language_code="ar",
                    summary_text=ar_conv.value,
                    confidence_score=ar_conv.confidence_score,
                    explanation=ar_conv.explanation,
                    inference_disclaimer=ar_conv.inference_disclaimer,
                ),
                SummaryItem(
                    summary_type="conversation_summary",
                    language_code="en",
                    summary_text=en_conv.value,
                    confidence_score=en_conv.confidence_score,
                    explanation=en_conv.explanation,
                    inference_disclaimer=en_conv.inference_disclaimer,
                ),
            ],
            relationship_predictions=predictions,
            inference_disclaimer=INFERENCE_DISCLAIMER,
        )
        self._write_repo.save_conversation_intelligence(conv_intel, execution_id)

    @staticmethod
    def _to_inference(inference_type: str, result) -> InferenceItem:
        return InferenceItem(
            inference_type=inference_type,
            value=result.value,
            confidence_score=result.confidence_score,
            explanation=result.explanation,
            inference_disclaimer=result.inference_disclaimer,
            supporting_evidence=result.supporting_evidence,
            model_version=result.model_version,
        )
