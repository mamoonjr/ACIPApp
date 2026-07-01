"""Graph module DTOs."""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class GraphSyncRequest:
    tenant_id: int
    batch_size: int = 5000
    run_analytics: bool = True
    run_betweenness: bool = False


@dataclass(frozen=True)
class GraphSyncResult:
    tenant_id: int
    phones_synced: int
    conversations_synced: int
    connected_edges_synced: int
    intelligence_edges_synced: int
    analytics_ran: bool
    duration_seconds: float


@dataclass(frozen=True)
class GraphNeighbor:
    phone_id: int
    international_format: str
    label: str | None
    relationship_rank: float | None
    total_weight: float | None


@dataclass(frozen=True)
class EgoNetwork:
    tenant_id: int
    phone_id: int
    international_format: str
    label: str | None
    degree: int | None
    pagerank: float | None
    influence_score: float | None
    community_id: int | None
    neighbors: list[GraphNeighbor]


@dataclass(frozen=True)
class PathNode:
    phone_id: int
    international_format: str
    label: str | None


@dataclass(frozen=True)
class ShortestPathResult:
    tenant_id: int
    source_phone_id: int
    target_phone_id: int
    hop_count: int
    path_weight: float
    nodes: list[PathNode]


@dataclass(frozen=True)
class InfluencerItem:
    phone_id: int
    international_format: str
    influence_score: float
    pagerank: float | None
    degree: int | None
    betweenness: float | None
    community_id: int | None


@dataclass(frozen=True)
class RankedRelationship:
    phone_a_id: int
    phone_b_id: int
    number_a: str
    number_b: str
    call_count: int
    sms_count: int
    relationship_rank: float
    last_contact_at: datetime | None
