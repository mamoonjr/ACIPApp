"""Celery graph sync and analytics tasks."""

from acip.config.settings import get_settings
from acip.modules.etl.infrastructure.workers.celery_app import celery_app
from acip.modules.graph.application.dtos.graph_dtos import GraphSyncRequest
from acip.modules.graph.application.services.graph_analytics_service import GraphAnalyticsService
from acip.modules.graph.application.services.graph_sync_service import GraphSyncService
from acip.modules.graph.infrastructure.clients.neo4j_graph_store import Neo4jGraphStore
from acip.modules.graph.infrastructure.persistence.sql_graph_extract_repository import (
    SqlGraphExtractRepository,
)
from acip.shared_kernel.infrastructure.database.session import (
    create_db_engine,
    create_session_factory,
    session_scope,
)
from acip.shared_kernel.infrastructure.logging import get_logger
from acip.shared_kernel.infrastructure.neo4j_client import create_neo4j_driver

logger = get_logger(__name__)


@celery_app.task(name="graph.sync_tenant", bind=True, max_retries=3)
def sync_graph_tenant(
    self,
    tenant_id: int,
    run_analytics: bool = True,
    run_betweenness: bool = False,
) -> dict[str, object]:
    """Sync SQL communication data to Neo4j and run graph analytics."""
    settings = get_settings()
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    driver = create_neo4j_driver(settings)
    graph_store = Neo4jGraphStore(driver)

    try:
        with session_scope(session_factory) as session:
            sync_service = GraphSyncService(
                SqlGraphExtractRepository(session),
                graph_store,
                GraphAnalyticsService(graph_store),
            )
            result = sync_service.sync(
                GraphSyncRequest(
                    tenant_id=tenant_id,
                    batch_size=settings.graph_sync_batch_size,
                    run_analytics=run_analytics,
                    run_betweenness=run_betweenness,
                )
            )
        return {
            "tenant_id": result.tenant_id,
            "phones_synced": result.phones_synced,
            "conversations_synced": result.conversations_synced,
            "connected_edges_synced": result.connected_edges_synced,
            "intelligence_edges_synced": result.intelligence_edges_synced,
            "analytics_ran": result.analytics_ran,
            "duration_seconds": result.duration_seconds,
        }
    except Exception as exc:
        logger.exception("graph_sync_failed", tenant_id=tenant_id)
        raise self.retry(exc=exc, countdown=settings.etl_retry_backoff_seconds) from exc
    finally:
        graph_store.close()
