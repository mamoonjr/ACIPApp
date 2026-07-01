"""CrossEncoder passage reranking for semantic search results."""

from __future__ import annotations

import numpy as np

from acip.modules.intelligence.infrastructure.ml.model_registry import get_reranker, is_reranker_available
from acip.shared_kernel.infrastructure.logging import get_logger

logger = get_logger(__name__)


def rerank_passages(
    query: str,
    passages: list[tuple[int, str, float]],
    top_k: int,
) -> list[tuple[int, float, float]]:
    """
    Rerank (sms_id, text, vector_score) tuples.

    Returns list of (sms_id, rerank_score, combined_score) sorted by combined_score desc.
    """
    if not passages:
        return []

    if not is_reranker_available():
        return [(sms_id, vector_score, vector_score) for sms_id, _, vector_score in passages[:top_k]]

    reranker = get_reranker()
    if reranker is None:
        return [(sms_id, vector_score, vector_score) for sms_id, _, vector_score in passages[:top_k]]

    pairs = [(query, text or "") for _, text, _ in passages]
    try:
        raw_scores = reranker.predict(pairs)
        score_list = _normalize_predict_output(raw_scores, len(passages))
    except Exception:
        logger.exception("reranker_predict_failed")
        return [(sms_id, vector_score, vector_score) for sms_id, _, vector_score in passages[:top_k]]

    scored: list[tuple[int, float, float]] = []
    for (sms_id, _text, vector_score), rerank_score in zip(passages, score_list, strict=True):
        rerank_f = _to_scalar_float(rerank_score)
        combined = 0.55 * rerank_f + 0.45 * vector_score
        scored.append((sms_id, rerank_f, combined))

    scored.sort(key=lambda item: item[2], reverse=True)
    return scored[:top_k]


def _normalize_predict_output(raw_scores: object, expected_len: int) -> list[object]:
    """Flatten CrossEncoder batch output into one score per passage."""
    arr = np.asarray(raw_scores, dtype=np.float64)
    if arr.ndim == 2 and arr.shape[1] > 1 and arr.shape[0] == expected_len:
        return [float(np.max(arr[i])) for i in range(arr.shape[0])]
    if arr.ndim >= 1 and arr.shape[0] == expected_len:
        return [arr[i] for i in range(arr.shape[0])]
    return list(raw_scores)  # type: ignore[arg-type]


def _to_scalar_float(value: object) -> float:
    """Normalize CrossEncoder output (scalar, 1-D, or 2-logit array) to float."""
    arr = np.asarray(value, dtype=np.float64).ravel()
    if arr.size == 0:
        return 0.0
    if arr.size == 1:
        return float(arr[0])
    # Multi-logit outputs: use highest score as relevance signal
    return float(np.max(arr))
