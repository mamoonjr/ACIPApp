"""Graph explorer API — Neo4j network analysis."""

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from acip.modules.graph.application.services.graph_query_service import GraphQueryService
from acip.modules.graph.infrastructure.persistence.sql_ego_network import build_sql_ego_network
from acip.modules.graph.infrastructure.persistence.sql_influencers_fallback import build_sql_influencers
from acip.modules.graph.infrastructure.workers.celery_dispatcher import CeleryGraphDispatcher
from acip.modules.graph.presentation.schemas.graph_schemas import (
    EgoNetworkSchema,
    GraphNeighborSchema,
    GraphSyncRequestSchema,
    GraphSyncResponseSchema,
    InfluencerSchema,
    PathNodeSchema,
    RankedRelationshipSchema,
    ShortestPathSchema,
)
from acip.modules.identity.domain.services.interfaces import AccessTokenClaims
from acip.modules.identity.presentation.permissions import require_permission
from acip.presentation.api.dependencies.async_db import AsyncDbSession
from acip.presentation.api.dependencies.graph import get_graph_query_service
from acip.presentation.responses import ApiResponse
from acip.shared_kernel.domain.exceptions import NotFoundError

router = APIRouter(prefix="/graph", tags=["Graph"])

RequireGraphRead = Annotated[AccessTokenClaims, Depends(require_permission("graph.read"))]
RequireGraphRefresh = Annotated[AccessTokenClaims, Depends(require_permission("graph.refresh"))]


@router.get("/phones/{phone_id}/network", response_model=ApiResponse[EgoNetworkSchema])
async def get_ego_network(
    phone_id: int,
    claims: RequireGraphRead,
    session: AsyncDbSession,
    service: GraphQueryService = Depends(get_graph_query_service),
    limit: int = Query(default=20, ge=1, le=100),
) -> ApiResponse[EgoNetworkSchema]:
    """One-hop ego network with relationship ranks and centrality metrics."""
    result = await asyncio.to_thread(service.get_ego_network, claims.tenant_id, phone_id, limit)
    if result is None:
        result = await build_sql_ego_network(session, claims.tenant_id, phone_id, limit)
    if result is None:
        raise NotFoundError("Phone", phone_id)
    return ApiResponse(
        data=EgoNetworkSchema(
            tenant_id=result.tenant_id,
            phone_id=result.phone_id,
            international_format=result.international_format,
            label=result.label,
            degree=result.degree,
            pagerank=result.pagerank,
            influence_score=result.influence_score,
            community_id=result.community_id,
            neighbors=[GraphNeighborSchema.model_validate(n.__dict__) for n in result.neighbors],
        )
    )


@router.get("/path", response_model=ApiResponse[ShortestPathSchema])
async def get_shortest_path(
    claims: RequireGraphRead,
    service: GraphQueryService = Depends(get_graph_query_service),
    source_phone_id: int = Query(...),
    target_phone_id: int = Query(...),
    max_hops: int = Query(default=6, ge=1, le=12),
) -> ApiResponse[ShortestPathSchema]:
    """Shortest path between two phones via CONNECTED_TO edges."""
    result = await asyncio.to_thread(
        service.get_shortest_path,
        claims.tenant_id,
        source_phone_id,
        target_phone_id,
        max_hops,
    )
    if result is None:
        raise NotFoundError("GraphPath", f"{source_phone_id}-{target_phone_id}")
    return ApiResponse(
        data=ShortestPathSchema(
            tenant_id=result.tenant_id,
            source_phone_id=result.source_phone_id,
            target_phone_id=result.target_phone_id,
            hop_count=result.hop_count,
            path_weight=result.path_weight,
            nodes=[PathNodeSchema.model_validate(n.__dict__) for n in result.nodes],
        )
    )


@router.get("/influencers", response_model=ApiResponse[list[InfluencerSchema]])
async def get_influencers(
    claims: RequireGraphRead,
    session: AsyncDbSession,
    service: GraphQueryService = Depends(get_graph_query_service),
    limit: int = Query(default=25, ge=1, le=100),
) -> ApiResponse[list[InfluencerSchema]]:
    """Top influencers by composite influence score (PageRank + degree + betweenness)."""
    items = await asyncio.to_thread(service.get_influencers, claims.tenant_id, limit)
    if not items:
        items = await build_sql_influencers(session, claims.tenant_id, limit)
    return ApiResponse(data=[InfluencerSchema.model_validate(i.__dict__) for i in items])


@router.get("/relationships/ranked", response_model=ApiResponse[list[RankedRelationshipSchema]])
async def get_ranked_relationships(
    claims: RequireGraphRead,
    service: GraphQueryService = Depends(get_graph_query_service),
    phone_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
) -> ApiResponse[list[RankedRelationshipSchema]]:
    """Relationship ranking by communication volume, recency, and mutuality."""
    items = await asyncio.to_thread(
        service.get_ranked_relationships, claims.tenant_id, phone_id, limit
    )
    return ApiResponse(
        data=[RankedRelationshipSchema.model_validate(i.__dict__) for i in items]
    )


@router.post("/sync", response_model=ApiResponse[GraphSyncResponseSchema])
async def enqueue_graph_sync(
    body: GraphSyncRequestSchema,
    claims: RequireGraphRefresh,
) -> ApiResponse[GraphSyncResponseSchema]:
    """Enqueue Celery job to sync SQL data to Neo4j and run analytics."""
    task_id = CeleryGraphDispatcher().enqueue(
        claims.tenant_id,
        run_analytics=body.run_analytics,
        run_betweenness=body.run_betweenness,
    )
    return ApiResponse(
        data=GraphSyncResponseSchema(tenant_id=claims.tenant_id, celery_task_id=task_id)
    )
