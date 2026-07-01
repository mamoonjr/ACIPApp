"""Run GDS graph analytics pipeline."""

from acip.modules.graph.application.ports.graph_ports import IGraphStore
from acip.shared_kernel.infrastructure.logging import get_logger

logger = get_logger(__name__)


class GraphAnalyticsService:
    """Execute Neo4j GDS analytics for a tenant."""

    def __init__(self, graph_store: IGraphStore) -> None:
        self._graph = graph_store

    def run_full_pipeline(self, tenant_id: int, *, run_betweenness: bool = False) -> None:
        self._graph.run_degree(tenant_id)
        communities = self._graph.run_community_detection(tenant_id)
        self._graph.run_pagerank(tenant_id)
        if run_betweenness:
            self._graph.run_betweenness(tenant_id)
        self._graph.run_influencers(tenant_id)
        self._graph.run_relationship_ranking(tenant_id)
        logger.info(
            "graph_analytics_complete",
            tenant_id=tenant_id,
            communities=communities,
            betweenness=run_betweenness,
        )
