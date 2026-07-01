"""Cached Arabic BERT embeddings and CrossEncoder reranker."""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass
from typing import Any

import numpy as np

from config import BERT_MODEL, EMBEDDING_DIMENSION, RERANKER_MODEL

logger = logging.getLogger(__name__)

_WHITESPACE = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class MLStackStatus:
    bert_available: bool
    reranker_available: bool
    embedding_dimension: int
    bert_model: str
    reranker_model: str


class _FeatureHashEmbedder:
    """Deterministic fallback when torch/transformers are unavailable."""

    def __init__(self, dimension: int = EMBEDDING_DIMENSION) -> None:
        self.dimension = dimension

    def encode(self, texts: list[str]) -> list[list[float]]:
        return [self._one(text) for text in texts]

    def _one(self, text: str) -> list[float]:
        normalized = _WHITESPACE.sub(" ", text.strip())
        vec = np.zeros(self.dimension, dtype=np.float32)
        for token in normalized.split():
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            for i in range(0, min(len(digest), self.dimension), 4):
                idx = int.from_bytes(digest[i : i + 4], "little") % self.dimension
                vec[idx] += 1.0
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec.tolist()


class ArabicBertEmbedder:
    def __init__(self, model_name: str = BERT_MODEL) -> None:
        from transformers import AutoModel, AutoTokenizer  # type: ignore[import-untyped]
        import torch  # type: ignore[import-untyped]

        self._torch = torch
        self._tokenizer = AutoTokenizer.from_pretrained(model_name)
        self._model = AutoModel.from_pretrained(model_name)
        self._model.eval()
        self.dimension = int(self._model.config.hidden_size)

    def encode(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        encoded = self._tokenizer(
            texts,
            padding=True,
            truncation=True,
            max_length=512,
            return_tensors="pt",
        )
        with self._torch.no_grad():
            outputs = self._model(**encoded)
            pooled = outputs.last_hidden_state[:, 0, :]
            normalized = self._torch.nn.functional.normalize(pooled, p=2, dim=1)
        return normalized.cpu().numpy().tolist()


class PassageReranker:
    def __init__(self, model_name: str = RERANKER_MODEL) -> None:
        from sentence_transformers import CrossEncoder  # type: ignore[import-untyped]

        self._model = CrossEncoder(model_name)

    def score(self, query: str, passages: list[str]) -> list[float]:
        if not passages:
            return []
        pairs = [[query, passage] for passage in passages]
        raw = self._model.predict(pairs)
        return [_to_scalar_float(item) for item in raw]


def _to_scalar_float(value: object) -> float:
    if hasattr(value, "item"):
        return float(value.item())  # type: ignore[union-attr]
    if hasattr(value, "__len__") and not isinstance(value, (str, bytes)):
        seq = list(value)  # type: ignore[arg-type]
        return float(seq[0]) if seq else 0.0
    return float(value)  # type: ignore[arg-type]


def build_embedder() -> ArabicBertEmbedder | _FeatureHashEmbedder:
    try:
        return ArabicBertEmbedder()
    except Exception as exc:  # noqa: BLE001 — graceful ML fallback
        logger.warning("bert_fallback_to_feature_hashing: %s", exc)
        return _FeatureHashEmbedder()


def build_reranker() -> PassageReranker | None:
    try:
        return PassageReranker()
    except Exception as exc:  # noqa: BLE001
        logger.warning("reranker_unavailable: %s", exc)
        return None


def get_ml_status(embedder: Any, reranker: PassageReranker | None) -> MLStackStatus:
    return MLStackStatus(
        bert_available=isinstance(embedder, ArabicBertEmbedder),
        reranker_available=reranker is not None,
        embedding_dimension=getattr(embedder, "dimension", EMBEDDING_DIMENSION),
        bert_model=BERT_MODEL,
        reranker_model=RERANKER_MODEL,
    )
