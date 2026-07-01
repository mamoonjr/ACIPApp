"""Celery application for ETL and analytics workers."""

from celery import Celery
from celery.schedules import crontab

from acip.config.settings import get_settings


def create_celery_app() -> Celery:
    """Create Celery app bound to Redis broker from settings."""
    settings = get_settings()
    broker = settings.celery_broker_url
    backend = settings.celery_result_backend

    app = Celery(
        "acip",
        broker=broker,
        backend=backend,
        include=[
            "acip.modules.etl.infrastructure.workers.tasks",
            "acip.modules.analytics.infrastructure.workers.tasks",
            "acip.modules.intelligence.infrastructure.workers.tasks",
            "acip.modules.graph.infrastructure.workers.tasks",
        ],
    )
    app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
        task_acks_late=True,
        worker_prefetch_multiplier=1,
    )

    if settings.stats_beat_enabled:
        app.conf.beat_schedule = {
            "refresh-materialized-stats-nightly": {
                "task": "analytics.refresh_materialized_stats",
                "schedule": crontab(hour=settings.stats_beat_hour_utc, minute=0),
                "kwargs": {
                    "tenant_id": settings.default_tenant_id,
                    "mode": "incremental",
                    "lookback_days": settings.stats_refresh_lookback_days,
                },
            },
        }

    return app


celery_app = create_celery_app()
