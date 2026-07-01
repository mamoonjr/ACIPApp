"""Graph explorer API schemas."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class GraphNeighborSchema(BaseModel):
    phone_id: int
    international_format: str
    label: str | None = None
    relationship_rank: float | None = None
    total_weight: float | None = None


class EgoNetworkSchema(BaseModel):
    tenant_id: int
    phone_id: int
    international_format: str
    label: str | None = None
    degree: int | None = None
    pagerank: float | None = None
    influence_score: float | None = None
    community_id: int | None = None
    neighbors: list[GraphNeighborSchema]


class PathNodeSchema(BaseModel):
    phone_id: int
    international_format: str
    label: str | None = None


class ShortestPathSchema(BaseModel):
    tenant_id: int
    source_phone_id: int
    target_phone_id: int
    hop_count: int
    path_weight: float
    nodes: list[PathNodeSchema]


class InfluencerSchema(BaseModel):
    phone_id: int
    international_format: str
    influence_score: float
    pagerank: float | None = None
    degree: int | None = None
    betweenness: float | None = None
    community_id: int | None = None


class RankedRelationshipSchema(BaseModel):
    phone_a_id: int
    phone_b_id: int
    number_a: str
    number_b: str
    call_count: int
    sms_count: int
    relationship_rank: float
    last_contact_at: datetime | None = None


class GraphSyncRequestSchema(BaseModel):
    run_analytics: bool = True
    run_betweenness: bool = False


class GraphSyncResponseSchema(BaseModel):
    tenant_id: int
    celery_task_id: str
    message: str = "Graph sync enqueued"
