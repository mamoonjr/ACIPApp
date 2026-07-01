"""Thread-safe lazy loading for heavy ML models (API + Streamlit)."""

from __future__ import annotations

import threading
from functools import lru_cache
from typing import Any

from acip.config.settings import Settings, get_settings
from acip.shared_kernel.infrastructure.logging import get_logger

logger = get_logger(__name__)

_lock = threading.Lock()
_bert_bundle: tuple[Any, Any] | None = None
_reranker: Any | None = None
_bert_load_failed = False
_reranker_load_failed = False


def _ml_enabled(settings: Settings | None = None) -> bool:
    cfg = settings or get_settings()
    return cfg.intelligence_use_bert_embeddings


def is_bert_available(settings: Settings | None = None) -> bool:
    """True when BERT embeddings are enabled and successfully loaded."""
    if not _ml_enabled(settings):
        return False
    if _bert_load_failed:
        return False
    get_bert_bundle(settings)
    return _bert_bundle is not None


def is_reranker_available(settings: Settings | None = None) -> bool:
    """True when CrossEncoder reranker is enabled and successfully loaded."""
    cfg = settings or get_settings()
    if not cfg.intelligence_use_reranker or not _ml_enabled(cfg):
        return False
    if _reranker_load_failed:
        return False
    get_reranker(cfg)
    return _reranker is not None


def get_bert_bundle(settings: Settings | None = None) -> tuple[Any, Any] | None:
    """Return (tokenizer, model) or None when unavailable."""
    global _bert_bundle, _bert_load_failed
    if not _ml_enabled(settings):
        return None
    if _bert_load_failed:
        return None
    if _bert_bundle is not None:
        return _bert_bundle

    with _lock:
        if _bert_bundle is not None:
            return _bert_bundle
        if _bert_load_failed:
            return None
        cfg = settings or get_settings()
        try:
            from transformers import AutoModel, AutoTokenizer

            logger.info("loading_bert_model", model=cfg.intelligence_embedding_model)
            tokenizer = AutoTokenizer.from_pretrained(cfg.intelligence_embedding_model)
            model = AutoModel.from_pretrained(cfg.intelligence_embedding_model)
            model.eval()
            _bert_bundle = (tokenizer, model)
            return _bert_bundle
        except Exception:
            logger.exception("bert_model_load_failed", model=cfg.intelligence_embedding_model)
            _bert_load_failed = True
            return None


def get_reranker(settings: Settings | None = None) -> Any | None:
    """Return CrossEncoder reranker or None when unavailable."""
    global _reranker, _reranker_load_failed
    cfg = settings or get_settings()
    if not cfg.intelligence_use_reranker or not _ml_enabled(cfg):
        return None
    if _reranker_load_failed:
        return None
    if _reranker is not None:
        return _reranker

    with _lock:
        if _reranker is not None:
            return _reranker
        if _reranker_load_failed:
            return None
        try:
            from sentence_transformers import CrossEncoder

            logger.info("loading_reranker_model", model=cfg.intelligence_reranker_model)
            _reranker = CrossEncoder(cfg.intelligence_reranker_model)
            return _reranker
        except Exception:
            logger.exception("reranker_model_load_failed", model=cfg.intelligence_reranker_model)
            _reranker_load_failed = True
            return None


@lru_cache(maxsize=1)
def reset_model_cache_for_tests() -> None:
    """Clear cached models — test helper only."""
    global _bert_bundle, _reranker, _bert_load_failed, _reranker_load_failed
    with _lock:
        _bert_bundle = None
        _reranker = None
        _bert_load_failed = False
        _reranker_load_failed = False
