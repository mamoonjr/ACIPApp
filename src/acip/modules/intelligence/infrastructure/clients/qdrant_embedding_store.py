"""Qdrant vector store for SMS embeddings."""

from __future__ import annotations

from typing import Any, Sequence
from uuid import UUID

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from acip.modules.intelligence.application.ports.intelligence_ports import IEmbeddingStore
from acip.shared_kernel.infrastructure.logging import get_logger

logger = get_logger(__name__)


class QdrantEmbeddingStore(IEmbeddingStore):
    """Production Qdrant adapter with tenant-scoped payload filters."""

    def __init__(self, client: QdrantClient, collection_name: str) -> None:
        self._client = client
        self._collection = collection_name
        self._ensured = False

    def ensure_collection(self, dimension: int) -> None:
        collections = {c.name for c in self._client.get_collections().collections}
        if self._collection in collections:
            info = self._client.get_collection(self._collection)
            current_dim = info.config.params.vectors.size  # type: ignore[union-attr]
            if int(current_dim) != dimension:
                logger.warning(
                    "qdrant_collection_dimension_mismatch_recreating",
                    collection=self._collection,
                    current_dim=current_dim,
                    expected_dim=dimension,
                )
                self._client.delete_collection(self._collection)
                collections.discard(self._collection)

        if self._collection not in collections:
            self._client.create_collection(
                collection_name=self._collection,
                vectors_config=qmodels.VectorParams(size=dimension, distance=qmodels.Distance.COSINE),
            )
            logger.info("qdrant_collection_created", collection=self._collection, dimension=dimension)
        self._ensured = True

    def recreate_collection(self, dimension: int) -> None:
        """Drop and recreate the embeddings collection."""
        if self._collection in {c.name for c in self._client.get_collections().collections}:
            self._client.delete_collection(self._collection)
        self._ensured = False
        self.ensure_collection(dimension)

    def upsert_sms_embedding(
        self,
        tenant_id: int,
        sms_id: int,
        vector: Sequence[float],
        payload: dict[str, Any],
    ) -> str:
        point_id = payload.get("point_id") or str(sms_id)
        self._client.upsert(
            collection_name=self._collection,
            points=[
                qmodels.PointStruct(
                    id=self._point_uuid(point_id),
                    vector=list(vector),
                    payload={**payload, "tenant_id": tenant_id, "sms_id": sms_id},
                )
            ],
        )
        return point_id

    def search(
        self,
        tenant_id: int,
        query_vector: Sequence[float],
        limit: int,
    ) -> list[tuple[int, float, dict]]:
        query_filter = qmodels.Filter(
            must=[
                qmodels.FieldCondition(
                    key="tenant_id",
                    match=qmodels.MatchValue(value=tenant_id),
                )
            ]
        )
        if hasattr(self._client, "query_points"):
            response = self._client.query_points(
                collection_name=self._collection,
                query=list(query_vector),
                query_filter=query_filter,
                limit=limit,
                with_payload=True,
            )
            results = response.points
        else:
            results = self._client.search(
                collection_name=self._collection,
                query_vector=list(query_vector),
                query_filter=query_filter,
                limit=limit,
                with_payload=True,
            )
        hits: list[tuple[int, float, dict]] = []
        for point in results:
            payload = dict(point.payload or {})
            sms_id = int(payload.get("sms_id", 0))
            hits.append((sms_id, float(point.score), payload))
        return hits

    @staticmethod
    def _point_uuid(point_id: str) -> str:
        try:
            UUID(point_id)
            return point_id
        except ValueError:
            return str(UUID(int=int.from_bytes(point_id.encode().ljust(16)[:16], "big")))
