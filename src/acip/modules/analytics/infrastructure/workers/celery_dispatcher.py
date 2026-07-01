"""Enqueue stats refresh via Celery."""

from acip.modules.analytics.infrastructure.workers.tasks import refresh_materialized_stats


class CeleryStatsRefreshDispatcher:
    """Dispatch materialized stats refresh to Celery workers."""

    def enqueue(
        self,
        tenant_id: int,
        mode: str = "incremental",
        lookback_days: int | None = None,
    ) -> str:
        result = refresh_materialized_stats.delay(tenant_id, mode, lookback_days)
        return str(result.id)
