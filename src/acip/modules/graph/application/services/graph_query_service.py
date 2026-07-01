"""Graph explorer read service."""

from acip.modules.graph.application.dtos.graph_dtos import (
    EgoNetwork,
    InfluencerItem,
    RankedRelationship,
    ShortestPathResult,
)
from acip.modules.graph.application.ports.graph_ports import IGraphStore


class GraphQueryService:
    """Read-side graph explorer queries."""

    def __init__(self, graph_store: IGraphStore) -> None:
        self._graph = graph_store

    def get_ego_network(self, tenant_id: int, phone_id: int, limit: int = 20) -> EgoNetwork | None:
        return self._graph.get_ego_network(tenant_id, phone_id, limit)

    def get_shortest_path(
        self,
        tenant_id: int,
        source_phone_id: int,
        target_phone_id: int,
        max_hops: int = 6,
    ) -> ShortestPathResult | None:
        return self._graph.get_shortest_path(
            tenant_id, source_phone_id, target_phone_id, max_hops
        )

    def get_influencers(self, tenant_id: int, limit: int = 25) -> list[InfluencerItem]:
        return self._graph.get_top_influencers(tenant_id, limit)

    def get_ranked_relationships(
        self, tenant_id: int, phone_id: int | None = None, limit: int = 50
    ) -> list[RankedRelationship]:
        return self._graph.get_ranked_relationships(tenant_id, phone_id, limit)
