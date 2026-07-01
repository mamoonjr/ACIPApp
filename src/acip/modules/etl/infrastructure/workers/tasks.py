"""Celery ETL tasks with full pipeline wiring."""

from acip.config.settings import get_settings
from acip.modules.audit.application.services.audit_service import AuditService
from acip.modules.audit.infrastructure.persistence.audit_repository import SqlAlchemyAuditRepository
from acip.modules.etl.infrastructure.factory import build_etl_pipeline, build_retry_service
from acip.modules.etl.infrastructure.persistence.import_job_repository import (
    SqlAlchemyImportJobRepository,
)
from acip.modules.etl.infrastructure.workers.celery_app import celery_app
from acip.shared_kernel.infrastructure.database.session import (
    create_db_engine,
    create_session_factory,
    session_scope,
)
from acip.shared_kernel.infrastructure.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(name="etl.run_import_job", bind=True, max_retries=3)
def run_import_job(
    self,
    import_job_id: int,
    source_options: dict[str, str] | None = None,
) -> dict[str, object]:
    """Execute ETL pipeline for an import job asynchronously."""
    settings = get_settings()
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)

    with session_scope(session_factory) as session:
        job_repo = SqlAlchemyImportJobRepository(session)
        job = job_repo.get_by_id(import_job_id)
        if job is None:
            logger.warning("import_job_not_found", import_job_id=import_job_id)
            return {"import_job_id": import_job_id, "status": "not_found"}

        audit = AuditService(SqlAlchemyAuditRepository(session))
        pipeline = build_etl_pipeline(session, settings)

        try:
            completed = pipeline.run(job, source_options or {})
            audit.log_import_complete(
                tenant_id=completed.tenant_id,
                import_job_id=import_job_id,
                success_count=completed.success_count,
                failed_count=completed.failed_count,
                skipped_count=completed.skipped_count,
            )
            if settings.stats_refresh_after_import and completed.success_count > 0:
                from acip.modules.analytics.infrastructure.workers.celery_dispatcher import (
                    CeleryStatsRefreshDispatcher,
                )

                task_id = CeleryStatsRefreshDispatcher().enqueue(
                    completed.tenant_id,
                    mode="incremental",
                    lookback_days=settings.stats_refresh_lookback_days,
                )
                logger.info(
                    "stats_refresh_enqueued_after_import",
                    import_job_id=import_job_id,
                    celery_task_id=task_id,
                )
            if (
                settings.intelligence_after_import
                and completed.success_count > 0
                and job.record_type.value == "SMS"
            ):
                from acip.modules.intelligence.infrastructure.workers.celery_dispatcher import (
                    CeleryIntelligenceDispatcher,
                )

                intel_task_id = CeleryIntelligenceDispatcher().enqueue(
                    completed.tenant_id,
                    import_batch_id=import_job_id,
                    limit=settings.intelligence_batch_size,
                )
                logger.info(
                    "intelligence_enqueued_after_import",
                    import_job_id=import_job_id,
                    celery_task_id=intel_task_id,
                )
            if settings.graph_sync_after_import and completed.success_count > 0:
                from acip.modules.graph.infrastructure.workers.celery_dispatcher import (
                    CeleryGraphDispatcher,
                )

                graph_task_id = CeleryGraphDispatcher().enqueue(
                    completed.tenant_id,
                    run_analytics=True,
                )
                logger.info(
                    "graph_sync_enqueued_after_import",
                    import_job_id=import_job_id,
                    celery_task_id=graph_task_id,
                )
            return {
                "import_job_id": import_job_id,
                "status": completed.status.value,
                "success_count": completed.success_count,
                "failed_count": completed.failed_count,
                "skipped_count": completed.skipped_count,
            }
        except Exception as exc:
            audit.log_import_failed(
                tenant_id=job.tenant_id,
                import_job_id=import_job_id,
                error=str(exc),
            )
            logger.exception("import_job_failed", import_job_id=import_job_id)
            raise self.retry(exc=exc, countdown=settings.etl_retry_backoff_seconds) from exc


@celery_app.task(name="etl.retry_failed_records")
def retry_failed_records(import_job_id: int, batch_size: int = 500) -> dict[str, object]:
    """Retry failed import records under max retry policy."""
    settings = get_settings()
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)

    with session_scope(session_factory) as session:
        retry_service = build_retry_service(session, settings)
        result = retry_service.retry_batch(import_job_id, batch_size)
        return {
            "import_job_id": import_job_id,
            "processed": result.processed,
            "success": result.success,
            "failed": result.failed,
            "skipped": result.skipped,
        }
