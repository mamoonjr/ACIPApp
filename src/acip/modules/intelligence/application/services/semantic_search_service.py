"""Semantic search over SMS embeddings with optional CrossEncoder reranking."""

from __future__ import annotations

from decimal import Decimal

from acip.config.settings import Settings, get_settings
from acip.modules.intelligence.application.dtos.intelligence_dtos import (
    SemanticSearchHit,
    SemanticSearchResult,
)
from acip.modules.intelligence.application.ports.intelligence_ports import IEmbeddingStore
from acip.modules.intelligence.domain.services.embedding import DEFAULT_DIMENSION, embed_text
from acip.modules.intelligence.infrastructure.ml.model_registry import is_reranker_available
from acip.modules.intelligence.infrastructure.ml.passage_reranker import rerank_passages
from acip.shared_kernel.infrastructure.database.models.ai import INFERENCE_DISCLAIMER


class SemanticSearchService:
    """Search SMS by semantic similarity via Qdrant, with optional reranking."""

    def __init__(
        self,
        embedding_store: IEmbeddingStore,
        embedding_dimension: int = DEFAULT_DIMENSION,
        settings: Settings | None = None,
    ) -> None:
        self._store = embedding_store
        self._dimension = embedding_dimension
        self._settings = settings or get_settings()
        self._store.ensure_collection(embedding_dimension)

    def search(
        self,
        tenant_id: int,
        query: str,
        limit: int = 20,
    ) -> SemanticSearchResult:
        """Run semantic search; results are inferences ranked by vector + reranker scores."""
        vector = embed_text(query, self._dimension)
        pool_limit = limit
        if is_reranker_available(self._settings):
            pool_limit = min(
                limit * max(self._settings.intelligence_reranker_pool_multiplier, 2),
                100,
            )

        raw_hits = self._store.search(tenant_id, vector, pool_limit)
        rerank_input = [
            (sms_id, str(payload.get("snippet") or ""), score) for sms_id, score, payload in raw_hits
        ]
        ranked = rerank_passages(query, rerank_input, limit)

        hit_by_id = {sms_id: (score, payload) for sms_id, score, payload in raw_hits}
        hits: list[SemanticSearchHit] = []
        for sms_id, rerank_score, combined_score in ranked:
            vector_score, payload = hit_by_id.get(sms_id, (combined_score, {}))
            confidence = Decimal(str(min(max(combined_score, 0.0), 1.0))).quantize(Decimal("0.0001"))
            explanation = (
                f"Vector score {vector_score:.4f}"
                + (f", reranker score {rerank_score:.4f}" if is_reranker_available(self._settings) else "")
                + " — ranking is an analytical inference, not proof of relevance"
            )
            hits.append(
                SemanticSearchHit(
                    sms_id=sms_id,
                    score=combined_score,
                    snippet=payload.get("snippet"),
                    confidence_score=confidence,
                    explanation=explanation,
                    inference_disclaimer=INFERENCE_DISCLAIMER,
                )
            )

        return SemanticSearchResult(
            query=query,
            hits=hits,
            clusters=[],
            inference_disclaimer=INFERENCE_DISCLAIMER,
        )
