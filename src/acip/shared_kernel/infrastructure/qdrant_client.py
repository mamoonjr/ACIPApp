"""Qdrant client factory."""

from qdrant_client import QdrantClient

from acip.config.settings import Settings


def create_qdrant_client(settings: Settings) -> QdrantClient:
    """Create Qdrant client from application settings."""
    return QdrantClient(url=settings.qdrant_url, check_compatibility=False)
