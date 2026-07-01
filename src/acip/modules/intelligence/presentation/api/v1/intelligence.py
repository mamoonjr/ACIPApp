"""SMS Intelligence Engine API."""

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends

from acip.modules.identity.domain.services.interfaces import AccessTokenClaims
from acip.modules.identity.presentation.permissions import require_permission
from acip.modules.intelligence.application.dtos.intelligence_dtos import SemanticSearchResult
from acip.modules.intelligence.application.services.semantic_search_service import SemanticSearchService
from acip.modules.intelligence.infrastructure.persistence.inference_read_repository import (
    AsyncInferenceReadRepository,
)
from acip.modules.intelligence.domain.services.semantic_clustering import cluster_semantic_hits
from acip.modules.intelligence.infrastructure.persistence.semantic_enrichment import enrich_semantic_hits
from acip.modules.intelligence.infrastructure.persistence.sql_semantic_fallback import search_sms_text_fallback
from acip.modules.intelligence.infrastructure.workers.celery_dispatcher import (
    CeleryIntelligenceDispatcher,
)
from acip.modules.intelligence.presentation.schemas.intelligence_schemas import (
    ConversationIntelligenceSchema,
    EntityMentionSchema,
    InferenceSchema,
    KeywordSchema,
    ProcessSmsRequest,
    ProcessSmsResponse,
    RelationshipPredictionSchema,
    RiskIndicatorSchema,
    SemanticSearchClusterSchema,
    SemanticSearchHitSchema,
    SemanticSearchRequest,
    SemanticSearchResponse,
    SentimentSchema,
    SmsIntelligenceSchema,
    SummarySchema,
    TopicSchema,
)
from acip.presentation.api.dependencies.async_db import AsyncDbSession
from acip.presentation.api.dependencies.intelligence import (
    get_inference_read_repository,
    get_semantic_search_service,
)
from acip.presentation.dependencies import get_settings_dependency
from acip.config.settings import Settings
from acip.presentation.responses import ApiResponse
from acip.shared_kernel.domain.exceptions import NotFoundError

router = APIRouter(prefix="/intelligence", tags=["SMS Intelligence"])

RequireIntelligenceRead = Annotated[
    AccessTokenClaims, Depends(require_permission("intelligence.read"))
]
RequireSemanticSearch = Annotated[
    AccessTokenClaims, Depends(require_permission("search.semantic"))
]
RequireIntelligenceRun = Annotated[
    AccessTokenClaims, Depends(require_permission("intelligence.run"))
]


def _sms_to_schema(result) -> SmsIntelligenceSchema:
    return SmsIntelligenceSchema(
        sms_id=result.sms_id,
        tenant_id=result.tenant_id,
        language_code=result.language_code,
        language_inference=InferenceSchema.model_validate(result.language_inference.__dict__)
        if result.language_inference
        else None,
        classification=InferenceSchema.model_validate(result.classification.__dict__)
        if result.classification
        else None,
        topics=[TopicSchema.model_validate(t.__dict__) for t in result.topics],
        entities=[EntityMentionSchema.model_validate(e.__dict__) for e in result.entities],
        keywords=[KeywordSchema.model_validate(k.__dict__) for k in result.keywords],
        sentiment=SentimentSchema.model_validate(result.sentiment.__dict__)
        if result.sentiment
        else None,
        summaries=[SummarySchema.model_validate(s.__dict__) for s in result.summaries],
        risk_indicators=[RiskIndicatorSchema.model_validate(r.__dict__) for r in result.risk_indicators],
        embedding_point_id=result.embedding_point_id,
        processed_at=result.processed_at,
    )


@router.get("/sms/{sms_id}", response_model=ApiResponse[SmsIntelligenceSchema])
async def get_sms_intelligence(
    sms_id: int,
    claims: RequireIntelligenceRead,
    repo: AsyncInferenceReadRepository = Depends(get_inference_read_repository),
) -> ApiResponse[SmsIntelligenceSchema]:
    """Retrieve persisted AI analysis for a single SMS."""
    result = await repo.get_sms_intelligence(claims.tenant_id, sms_id)
    if result is None:
        raise NotFoundError("SmsIntelligence", sms_id)
    return ApiResponse(data=_sms_to_schema(result))


@router.get(
    "/conversations/{conversation_id}",
    response_model=ApiResponse[ConversationIntelligenceSchema],
)
async def get_conversation_intelligence(
    conversation_id: str,
    claims: RequireIntelligenceRead,
    repo: AsyncInferenceReadRepository = Depends(get_inference_read_repository),
) -> ApiResponse[ConversationIntelligenceSchema]:
    """Conversation summary and relationship predictions."""
    result = await repo.get_conversation_intelligence(claims.tenant_id, conversation_id)
    if result is None:
        raise NotFoundError("ConversationIntelligence", conversation_id)
    return ApiResponse(
        data=ConversationIntelligenceSchema(
            conversation_id=result.conversation_id,
            tenant_id=result.tenant_id,
            message_count=result.message_count,
            summaries=[SummarySchema.model_validate(s.__dict__) for s in result.summaries],
            relationship_predictions=[
                RelationshipPredictionSchema.model_validate(p.__dict__)
                for p in result.relationship_predictions
            ],
            inference_disclaimer=result.inference_disclaimer,
        )
    )


@router.post("/semantic-search", response_model=ApiResponse[SemanticSearchResponse])
async def semantic_search(
    body: SemanticSearchRequest,
    claims: RequireSemanticSearch,
    session: AsyncDbSession,
    service: SemanticSearchService = Depends(get_semantic_search_service),
    settings: Settings = Depends(get_settings_dependency),
) -> ApiResponse[SemanticSearchResponse]:
    """Semantic search over SMS embeddings — results are ranked inferences."""
    result = await asyncio.to_thread(service.search, claims.tenant_id, body.query, body.limit)
    if not result.hits:
        fallback_hits = await search_sms_text_fallback(
            session,
            claims.tenant_id,
            body.query,
            body.limit,
            settings.intelligence_embedding_dimension,
        )
        if fallback_hits:
            result = SemanticSearchResult(
                query=body.query,
                hits=fallback_hits,
                clusters=[],
                inference_disclaimer=result.inference_disclaimer,
            )

    hits = await enrich_semantic_hits(session, claims.tenant_id, result.hits)
    clusters = cluster_semantic_hits(hits)
    result = SemanticSearchResult(
        query=result.query,
        hits=hits,
        clusters=clusters,
        inference_disclaimer=result.inference_disclaimer,
    )

    return ApiResponse(
        data=SemanticSearchResponse(
            query=result.query,
            hits=[SemanticSearchHitSchema.model_validate(h.__dict__) for h in result.hits],
            clusters=[
                SemanticSearchClusterSchema(
                    cluster_label=c.cluster_label,
                    final_confidence=c.final_confidence,
                    hits=[SemanticSearchHitSchema.model_validate(h.__dict__) for h in c.hits],
                    context_type=c.context_type,
                )
                for c in result.clusters
            ],
            inference_disclaimer=result.inference_disclaimer,
        )
    )


@router.post("/sms/process", response_model=ApiResponse[ProcessSmsResponse])
async def enqueue_sms_processing(
    body: ProcessSmsRequest,
    claims: RequireIntelligenceRun,
) -> ApiResponse[ProcessSmsResponse]:
    """Enqueue Celery job to run SMS intelligence pipeline."""
    task_id = CeleryIntelligenceDispatcher().enqueue(
        claims.tenant_id,
        sms_ids=body.sms_ids,
        import_batch_id=body.import_batch_id,
        limit=body.limit,
    )
    return ApiResponse(
        data=ProcessSmsResponse(
            tenant_id=claims.tenant_id,
            celery_task_id=task_id,
        )
    )
