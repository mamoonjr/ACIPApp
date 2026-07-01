"""Arabic BERT dense embeddings (768-dim) via asafaya/bert-base-arabic."""

from __future__ import annotations

import math

from acip.config.settings import get_settings
from acip.modules.intelligence.infrastructure.ml.model_registry import get_bert_bundle, is_bert_available
from acip.shared_kernel.infrastructure.logging import get_logger

logger = get_logger(__name__)

BERT_DIMENSION = 768


def embed_text_bert(text: str) -> list[float]:
    """Generate a normalized 768-dim embedding using Arabic BERT mean pooling."""
    bundle = get_bert_bundle()
    if bundle is None:
        raise RuntimeError("BERT model is not available")

    tokenizer, model = bundle
    try:
        import torch
    except ImportError as exc:
        raise RuntimeError("torch is required for BERT embeddings") from exc

    inputs = tokenizer(
        text,
        return_tensors="pt",
        truncation=True,
        max_length=512,
        padding=True,
    )
    with torch.no_grad():
        outputs = model(**inputs)

    token_embeddings = outputs.last_hidden_state
    attention_mask = inputs["attention_mask"]
    mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
    summed = (token_embeddings * mask_expanded).sum(dim=1)
    counts = mask_expanded.sum(dim=1).clamp(min=1e-9)
    pooled = summed / counts
    vector = pooled[0].tolist()

    norm = math.sqrt(sum(v * v for v in vector))
    if norm > 0:
        vector = [v / norm for v in vector]
    return vector


def embed_text_bert_or_fallback(text: str, hash_dimension: int) -> tuple[list[float], str]:
    """Embed with BERT when loaded; otherwise signal caller to use hashing fallback."""
    if is_bert_available():
        return embed_text_bert(text), "asafaya/bert-base-arabic"
    settings = get_settings()
    if settings.intelligence_use_bert_embeddings:
        logger.warning("bert_unavailable_using_hash_fallback")
    return [], "feature-hash"
