"""FastAPI dependencies for SMS intelligence."""

from fastapi import Depends

from acip.config.settings import Settings
from acip.modules.intelligence.application.services.semantic_search_service import SemanticSearchService
from acip.modules.intelligence.infrastructure.clients.qdrant_embedding_store import QdrantEmbeddingStore
from acip.modules.intelligence.infrastructure.persistence.inference_read_repository import (
    AsyncInferenceReadRepository,
)
from acip.presentation.api.dependencies.async_db import AsyncDbSession
from acip.presentation.dependencies import get_settings_dependency
from acip.shared_kernel.infrastructure.qdrant_client import create_qdrant_client


async def get_inference_read_repository(session: AsyncDbSession) -> AsyncInferenceReadRepository:
    return AsyncInferenceReadRepository(session)


def get_semantic_search_service(
    settings: Settings = Depends(get_settings_dependency),
) -> SemanticSearchService:
    client = create_qdrant_client(settings)
    store = QdrantEmbeddingStore(client, settings.qdrant_collection)
    return SemanticSearchService(
        store,
        embedding_dimension=settings.intelligence_embedding_dimension,
        settings=settings,
    )
