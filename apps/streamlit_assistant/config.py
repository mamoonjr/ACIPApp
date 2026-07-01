"""Runtime configuration for the Smart Behavior Assistant."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent
DATA_DIR = APP_ROOT / "data"
DEFAULT_SQLITE_PATH = DATA_DIR / "intelligence.db"

BERT_MODEL = os.getenv("INTELLIGENCE_EMBEDDING_MODEL", "asafaya/bert-base-arabic")
RERANKER_MODEL = os.getenv(
    "INTELLIGENCE_RERANKER_MODEL",
    "amberoad/bert-multilingual-passage-reranking-msmarco",
)
EMBEDDING_DIMENSION = int(os.getenv("INTELLIGENCE_EMBEDDING_DIMENSION", "768"))
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "sms_embeddings")
SQLITE_PATH = Path(os.getenv("ASSISTANT_SQLITE_PATH", str(DEFAULT_SQLITE_PATH)))


@dataclass(frozen=True, slots=True)
class ContextStyle:
    key: str
    label_ar: str
    badge_class: str
    color_hex: str


CONTEXT_STYLES: dict[str, ContextStyle] = {
    "business": ContextStyle(
        key="business",
        label_ar="سياق أعمال",
        badge_class="badge-business",
        color_hex="#10b981",
    ),
    "finance": ContextStyle(
        key="finance",
        label_ar="سياق مالي",
        badge_class="badge-finance",
        color_hex="#ef4444",
    ),
    "casual": ContextStyle(
        key="casual",
        label_ar="عام / غير مصنّف",
        badge_class="badge-casual",
        color_hex="#f59e0b",
    ),
}
