"""Qdrant vector layer with deduplicated grouping."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from config import EMBEDDING_DIMENSION, QDRANT_COLLECTION, QDRANT_URL
from message_context import ContextType, classify_message_context, dominant_context
from ml_stack import PassageReranker

_WHITESPACE = re.compile(r"\s+")


@dataclass(slots=True)
class VectorHit:
    point_id: str
    text: str
    sender_phone: str
    recipient_phone: str | None
    sent_at: str
    vector_score: float
    rerank_score: float | None = None
    combined_score: float = 0.0
    context_type: ContextType = "casual"


@dataclass(slots=True)
class GroupedSnippet:
    canonical_text: str
    context_type: ContextType
    point_ids: list[str] = field(default_factory=list)
    phone_numbers: list[str] = field(default_factory=list)
    timestamps: list[str] = field(default_factory=list)
    vector_scores: list[float] = field(default_factory=list)
    rerank_scores: list[float] = field(default_factory=list)
    combined_score: float = 0.0
    occurrence_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "canonical_text": self.canonical_text,
            "context_type": self.context_type,
            "point_ids": self.point_ids,
            "phone_numbers": sorted(set(self.phone_numbers)),
            "timestamps": self.timestamps,
            "vector_scores": self.vector_scores,
            "rerank_scores": self.rerank_scores,
            "combined_score": self.combined_score,
            "occurrence_count": self.occurrence_count,
        }


def normalize_text(text: str) -> str:
    return _WHITESPACE.sub(" ", text.strip())


def group_hits_by_text(hits: list[VectorHit]) -> list[GroupedSnippet]:
    buckets: dict[str, GroupedSnippet] = {}
    for hit in hits:
        key = normalize_text(hit.text)
        if key not in buckets:
            buckets[key] = GroupedSnippet(
                canonical_text=hit.text.strip(),
                context_type=classify_message_context(hit.text),
            )
        group = buckets[key]
        group.point_ids.append(hit.point_id)
        group.phone_numbers.extend(
            phone for phone in (hit.sender_phone, hit.recipient_phone) if phone
        )
        group.timestamps.append(hit.sent_at)
        group.vector_scores.append(hit.vector_score)
        if hit.rerank_score is not None:
            group.rerank_scores.append(hit.rerank_score)
        group.combined_score = max(group.combined_score, hit.combined_score)
        group.occurrence_count += 1

    grouped = list(buckets.values())
    grouped.sort(key=lambda item: item.combined_score, reverse=True)
    for item in grouped:
        item.context_type = dominant_context([item.canonical_text])
    return grouped


class QdrantMessageStore:
    def __init__(
        self,
        url: str = QDRANT_URL,
        collection: str = QDRANT_COLLECTION,
    ) -> None:
        self._client = QdrantClient(url=url, timeout=30)
        self._collection = collection

    def ensure_collection(self, dimension: int) -> None:
        names = {c.name for c in self._client.get_collections().collections}
        if self._collection in names:
            info = self._client.get_collection(self._collection)
            current_dim = int(info.config.params.vectors.size)  # type: ignore[union-attr]
            if current_dim != dimension:
                self._client.delete_collection(self._collection)
                names.discard(self._collection)
        if self._collection not in names:
            self._client.create_collection(
                collection_name=self._collection,
                vectors_config=qmodels.VectorParams(size=dimension, distance=qmodels.Distance.COSINE),
            )

    def upsert_messages(
        self,
        records: list[dict[str, Any]],
        embedder: Any,
    ) -> int:
        if not records:
            return 0
        texts = [str(r["message_body"]) for r in records]
        vectors = embedder.encode(texts)
        dimension = len(vectors[0])
        self.ensure_collection(dimension)

        points: list[qmodels.PointStruct] = []
        for record, vector in zip(records, vectors, strict=True):
            point_id = str(record.get("qdrant_point_id") or record.get("id"))
            payload = {
                "text": record["message_body"],
                "sender_phone": record.get("sender_phone", ""),
                "recipient_phone": record.get("recipient_phone"),
                "sent_at": record.get("sent_at", ""),
                "sqlite_id": record.get("id"),
            }
            points.append(
                qmodels.PointStruct(
                    id=point_id,
                    vector=vector,
                    payload=payload,
                )
            )
        self._client.upsert(collection_name=self._collection, points=points)
        return len(points)

    def search(
        self,
        query_vector: list[float],
        query_text: str,
        *,
        limit: int = 20,
        reranker: PassageReranker | None = None,
        score_threshold: float | None = None,
    ) -> list[GroupedSnippet]:
        fetch_limit = limit * 3 if reranker else limit
        results = self._client.search(
            collection_name=self._collection,
            query_vector=query_vector,
            limit=fetch_limit,
            score_threshold=score_threshold,
            with_payload=True,
        )

        hits: list[VectorHit] = []
        for point in results:
            payload = point.payload or {}
            text = str(payload.get("text") or payload.get("message_body") or "")
            if not text.strip():
                continue
            hits.append(
                VectorHit(
                    point_id=str(point.id),
                    text=text,
                    sender_phone=str(payload.get("sender_phone") or ""),
                    recipient_phone=(
                        str(payload.get("recipient_phone"))
                        if payload.get("recipient_phone")
                        else None
                    ),
                    sent_at=str(payload.get("sent_at") or ""),
                    vector_score=float(point.score or 0.0),
                )
            )

        if reranker and hits:
            rerank_scores = reranker.score(query_text, [hit.text for hit in hits])
            for hit, rerank_score in zip(hits, rerank_scores, strict=True):
                hit.rerank_score = rerank_score
                hit.combined_score = 0.55 * rerank_score + 0.45 * hit.vector_score
            hits.sort(key=lambda item: item.combined_score, reverse=True)
            hits = hits[:limit]
        else:
            for hit in hits:
                hit.combined_score = hit.vector_score
            hits = hits[:limit]

        return group_hits_by_text(hits)

    def scroll_all_grouped(self, *, limit: int = 200) -> list[GroupedSnippet]:
        points, _ = self._client.scroll(
            collection_name=self._collection,
            limit=limit,
            with_payload=True,
            with_vectors=False,
        )
        hits: list[VectorHit] = []
        for point in points:
            payload = point.payload or {}
            text = str(payload.get("text") or "")
            if not text.strip():
                continue
            hits.append(
                VectorHit(
                    point_id=str(point.id),
                    text=text,
                    sender_phone=str(payload.get("sender_phone") or ""),
                    recipient_phone=(
                        str(payload.get("recipient_phone"))
                        if payload.get("recipient_phone")
                        else None
                    ),
                    sent_at=str(payload.get("sent_at") or ""),
                    vector_score=1.0,
                    combined_score=1.0,
                )
            )
        return group_hits_by_text(hits)

    def collection_stats(self) -> dict[str, Any]:
        try:
            info = self._client.get_collection(self._collection)
            return {
                "exists": True,
                "points_count": int(info.points_count or 0),
                "dimension": int(info.config.params.vectors.size),  # type: ignore[union-attr]
            }
        except Exception:  # noqa: BLE001
            return {"exists": False, "points_count": 0, "dimension": EMBEDDING_DIMENSION}
