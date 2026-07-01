"""Celery tasks for SMS intelligence processing."""

from acip.config.settings import get_settings
from acip.modules.etl.infrastructure.workers.celery_app import celery_app
from acip.modules.intelligence.application.dtos.intelligence_dtos import SmsBatchProcessRequest
from acip.modules.intelligence.application.services.sms_intelligence_engine import SmsIntelligenceEngine
from acip.modules.intelligence.infrastructure.clients.qdrant_embedding_store import QdrantEmbeddingStore
from acip.modules.intelligence.infrastructure.persistence.inference_write_repository import (
    InferenceWriteRepository,
)
from acip.shared_kernel.infrastructure.database.session import (
    create_db_engine,
    create_session_factory,
    session_scope,
)
from acip.shared_kernel.infrastructure.logging import get_logger
from acip.shared_kernel.infrastructure.qdrant_client import create_qdrant_client

logger = get_logger(__name__)


@celery_app.task(name="intelligence.process_sms_batch", bind=True, max_retries=3)
def process_sms_intelligence(
    self,
    tenant_id: int,
    sms_ids: list[int] | None = None,
    import_batch_id: int | None = None,
    limit: int = 500,
) -> dict[str, object]:
    """Run SMS intelligence pipeline for unprocessed or specified messages."""
    settings = get_settings()
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)

    with session_scope(session_factory) as session:
        embedding_store = None
        try:
            client = create_qdrant_client(settings)
            embedding_store = QdrantEmbeddingStore(client, settings.qdrant_collection)
        except Exception:
            logger.warning("qdrant_unavailable_intelligence_embeddings_disabled")

        intel_engine = SmsIntelligenceEngine(
            InferenceWriteRepository(session),
            embedding_store=embedding_store,
            embedding_dimension=settings.intelligence_embedding_dimension,
        )
        try:
            result = intel_engine.process_batch(
                SmsBatchProcessRequest(
                    tenant_id=tenant_id,
                    sms_ids=sms_ids,
                    import_batch_id=import_batch_id,
                    limit=limit,
                )
            )
            logger.info(
                "sms_intelligence_batch_complete",
                tenant_id=tenant_id,
                processed=result.processed_count,
                failed=result.failed_count,
            )
            return {
                "tenant_id": tenant_id,
                "processed_count": result.processed_count,
                "failed_count": result.failed_count,
                "skipped_count": result.skipped_count,
            }
        except Exception as exc:
            logger.exception("sms_intelligence_batch_failed", tenant_id=tenant_id)
            raise self.retry(exc=exc, countdown=settings.etl_retry_backoff_seconds) from exc
