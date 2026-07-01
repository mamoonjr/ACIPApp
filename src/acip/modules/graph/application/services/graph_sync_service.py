"""Graph sync orchestration — SQL extract to Neo4j."""

from __future__ import annotations

import time

from acip.modules.graph.application.dtos.graph_dtos import GraphSyncRequest, GraphSyncResult
from acip.modules.graph.application.ports.graph_ports import IGraphExtractRepository, IGraphStore
from acip.modules.graph.application.services.graph_analytics_service import GraphAnalyticsService
from acip.shared_kernel.infrastructure.logging import get_logger

logger = get_logger(__name__)


class GraphSyncService:
    """Sync SQL communication data into Neo4j and optionally run analytics."""

    def __init__(
        self,
        extract_repo: IGraphExtractRepository,
        graph_store: IGraphStore,
        analytics_service: GraphAnalyticsService,
    ) -> None:
        self._extract = extract_repo
        self._graph = graph_store
        self._analytics = analytics_service

    def sync(self, request: GraphSyncRequest) -> GraphSyncResult:
        started = time.perf_counter()
        self._graph.ensure_schema()

        phones = self._batch_sync(
            request.batch_size,
            lambda offset: self._extract.fetch_phones(request.tenant_id, request.batch_size, offset),
            lambda rows: self._graph.upsert_phones(request.tenant_id, rows),
        )
        conversations = self._batch_sync(
            request.batch_size,
            lambda offset: self._extract.fetch_conversations(
                request.tenant_id, request.batch_size, offset
            ),
            lambda rows: self._graph.upsert_conversations(request.tenant_id, rows),
        )
        connected = self._batch_sync(
            request.batch_size,
            lambda offset: self._extract.fetch_relationships(
                request.tenant_id, request.batch_size, offset
            ),
            lambda rows: self._graph.upsert_connected(request.tenant_id, rows),
        )
        topic_rows = self._batch_sync(
            request.batch_size,
            lambda offset: self._extract.fetch_topic_links(
                request.tenant_id, request.batch_size, offset
            ),
            lambda rows: 0,
            collect=True,
        )
        mention_rows = self._batch_sync(
            request.batch_size,
            lambda offset: self._extract.fetch_entity_mentions(
                request.tenant_id, request.batch_size, offset
            ),
            lambda rows: 0,
            collect=True,
        )
        intelligence = self._graph.upsert_intelligence(
            request.tenant_id, topic_rows, mention_rows
        )

        analytics_ran = False
        if request.run_analytics and (phones > 0 or connected > 0):
            self._analytics.run_full_pipeline(
                request.tenant_id,
                run_betweenness=request.run_betweenness,
            )
            analytics_ran = True

        duration = time.perf_counter() - started
        logger.info(
            "graph_sync_complete",
            tenant_id=request.tenant_id,
            phones=phones,
            conversations=conversations,
            connected=connected,
            duration=duration,
        )
        return GraphSyncResult(
            tenant_id=request.tenant_id,
            phones_synced=phones,
            conversations_synced=conversations,
            connected_edges_synced=connected,
            intelligence_edges_synced=intelligence,
            analytics_ran=analytics_ran,
            duration_seconds=round(duration, 2),
        )

    def _batch_sync(
        self,
        batch_size: int,
        fetch,
        upsert,
        *,
        collect: bool = False,
    ) -> list | int:
        offset = 0
        total = 0
        collected: list[dict] = []
        while True:
            rows = fetch(offset)
            if not rows:
                break
            if collect:
                collected.extend(rows)
            else:
                total += upsert(rows)
            if len(rows) < batch_size:
                break
            offset += len(rows)
        return collected if collect else total
