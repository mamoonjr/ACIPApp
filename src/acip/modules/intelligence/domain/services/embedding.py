"""Multilingual embedding for semantic search — BERT Arabic with hashing fallback."""

from __future__ import annotations

import hashlib
import math
import re
from typing import Sequence

HASH_DIMENSION = 384
BERT_DIMENSION = 768
DEFAULT_DIMENSION = BERT_DIMENSION


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[\u0600-\u06FF]+|[A-Za-z0-9]+", text.lower())


def embed_text_hash(text: str, dimension: int = HASH_DIMENSION) -> list[float]:
    """Generate a normalized embedding vector via feature hashing (offline fallback)."""
    vector = [0.0] * dimension
    if not text.strip():
        return vector

    tokens = _tokenize(text)
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        for i in range(0, min(len(digest), dimension), 2):
            idx = int.from_bytes(digest[i : i + 2], "big") % dimension
            sign = 1.0 if digest[i] % 2 == 0 else -1.0
            vector[idx] += sign

    for n in range(2, 4):
        for i in range(len(tokens) - n + 1):
            ngram = " ".join(tokens[i : i + n])
            digest = hashlib.sha256(ngram.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:2], "big") % dimension
            vector[idx] += 1.0

    norm = math.sqrt(sum(v * v for v in vector))
    if norm > 0:
        vector = [v / norm for v in vector]
    return vector


def embed_text(text: str, dimension: int | None = None) -> list[float]:
    """
    Embed text using Arabic BERT when ML stack is enabled and loaded.

    Falls back to feature hashing when BERT/torch are unavailable.
    """
    from acip.modules.intelligence.infrastructure.ml.bert_embedder import (
        embed_text_bert,
        embed_text_bert_or_fallback,
    )
    from acip.modules.intelligence.infrastructure.ml.model_registry import is_bert_available

    if is_bert_available():
        return embed_text_bert(text)

    vector, _model = embed_text_bert_or_fallback(text, dimension or HASH_DIMENSION)
    if vector:
        return vector

    return embed_text_hash(text, dimension or HASH_DIMENSION)


def embedding_dimension() -> int:
    """Return active embedding dimension based on loaded backend."""
    from acip.modules.intelligence.infrastructure.ml.model_registry import is_bert_available

    return BERT_DIMENSION if is_bert_available() else HASH_DIMENSION


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    """Cosine similarity between two vectors."""
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)
