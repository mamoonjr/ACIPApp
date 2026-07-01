"""Enqueue graph sync jobs."""

from acip.modules.graph.infrastructure.workers.tasks import sync_graph_tenant


class CeleryGraphDispatcher:
    """Dispatch Neo4j graph sync to Celery."""

    def enqueue(
        self,
        tenant_id: int,
        *,
        run_analytics: bool = True,
        run_betweenness: bool = False,
    ) -> str:
        result = sync_graph_tenant.delay(
            tenant_id,
            run_analytics=run_analytics,
            run_betweenness=run_betweenness,
        )
        return str(result.id)
