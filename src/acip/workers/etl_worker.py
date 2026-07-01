"""Celery worker entrypoint for ETL jobs.

Run locally:
    celery -A acip.workers.etl_worker worker --loglevel=info -Q celery
"""

from acip.modules.etl.infrastructure.workers.celery_app import celery_app

__all__ = ["celery_app"]
