"""Celery tasks for analytics materialized stats refresh."""

from acip.config.settings import get_settings
from acip.modules.analytics.application.dtos.stats_refresh_dtos import RefreshMode, StatsRefreshCommand
from acip.modules.analytics.application.services.stats_refresh_service import StatsRefreshService
from acip.modules.etl.infrastructure.workers.celery_app import celery_app
from acip.shared_kernel.infrastructure.database.session import (
    create_db_engine,
    create_session_factory,
    session_scope,
)
from acip.shared_kernel.infrastructure.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(name="analytics.refresh_materialized_stats", bind=True, max_retries=2)
def refresh_materialized_stats(
    self,
    tenant_id: int,
    mode: str = "incremental",
    lookback_days: int = 7,
) -> dict[str, object]:
    """Rebuild materialized statistics for a tenant."""
    settings = get_settings()
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    effective_lookback = lookback_days or settings.stats_refresh_lookback_days

    try:
        with session_scope(session_factory) as session:
            service = StatsRefreshService(session)
            result = service.run(
                StatsRefreshCommand(
                    tenant_id=tenant_id,
                    mode=RefreshMode(mode),
                    lookback_days=effective_lookback,
                )
            )
            return {
                "tenant_id": result.tenant_id,
                "mode": result.mode,
                "from_date": result.from_date.isoformat(),
                "to_date": result.to_date.isoformat(),
                "duration_seconds": result.duration_seconds,
                "steps": result.steps,
            }
    except Exception as exc:
        logger.exception("stats_refresh_failed", tenant_id=tenant_id)
        raise self.retry(exc=exc, countdown=settings.etl_retry_backoff_seconds) from exc
