"""Celery-backed import task dispatcher."""

from acip.modules.etl.application.ports.task_dispatcher import IImportTaskDispatcher
from acip.modules.etl.infrastructure.workers.tasks import retry_failed_records, run_import_job


class CeleryImportTaskDispatcher(IImportTaskDispatcher):
    """Dispatch ETL tasks to Celery workers."""

    def enqueue_run(self, import_job_id: int, source_options: dict[str, str]) -> str:
        result = run_import_job.delay(import_job_id, source_options)
        return str(result.id)

    def enqueue_retry(self, import_job_id: int, batch_size: int) -> str:
        result = retry_failed_records.delay(import_job_id, batch_size)
        return str(result.id)
