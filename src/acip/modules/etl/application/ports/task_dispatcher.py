"""Async task dispatch port for import jobs."""

from abc import ABC, abstractmethod


class IImportTaskDispatcher(ABC):
    """Enqueue ETL jobs for background processing."""

    @abstractmethod
    def enqueue_run(self, import_job_id: int, source_options: dict[str, str]) -> str:
        """Enqueue import job; return Celery task id."""
        ...

    @abstractmethod
    def enqueue_retry(self, import_job_id: int, batch_size: int) -> str:
        """Enqueue retry task; return Celery task id."""
        ...
