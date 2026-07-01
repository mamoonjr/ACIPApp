"""Import job application service."""

from acip.modules.etl.application.dtos.import_dtos import StartImportCommand
from acip.modules.etl.application.ports.task_dispatcher import IImportTaskDispatcher
from acip.modules.etl.domain.entities.import_job import ImportJob
from acip.modules.etl.domain.enums.import_status import ImportStatus
from acip.modules.etl.domain.services.interfaces import IImportJobRepository
from acip.shared_kernel.domain.exceptions import NotFoundError


class ImportService:
    """Manages ETL import job lifecycle."""

    def __init__(
        self,
        job_repository: IImportJobRepository,
        task_dispatcher: IImportTaskDispatcher | None = None,
    ) -> None:
        self._jobs = job_repository
        self._dispatcher = task_dispatcher

    def start_import(self, command: StartImportCommand) -> tuple[ImportJob, str | None]:
        """Create a pending import job and optionally enqueue processing."""
        job = ImportJob(
            tenant_id=command.tenant_id,
            job_name=command.job_name,
            record_type=command.record_type,
            source_type=command.source_type,
            plugin_id=command.plugin_id,
            source_location=command.source_location,
            status=ImportStatus.PENDING,
            created_by_user_id=command.created_by_user_id,
        )
        job = self._jobs.add(job)
        task_id: str | None = None
        if self._dispatcher is not None and job.import_job_id is not None:
            task_id = self._dispatcher.enqueue_run(job.import_job_id, command.source_options)
        return job, task_id

    def get_job(self, import_job_id: int, tenant_id: int) -> ImportJob:
        """Return import job scoped to tenant or raise NotFoundError."""
        job = self._jobs.get_by_id(import_job_id)
        if job is None or job.tenant_id != tenant_id:
            raise NotFoundError("ImportJob", import_job_id)
        return job

    def enqueue_retry(self, import_job_id: int, tenant_id: int, batch_size: int) -> str:
        """Validate job ownership and enqueue retry task."""
        job = self.get_job(import_job_id, tenant_id)
        if self._dispatcher is None:
            raise RuntimeError("Task dispatcher not configured")
        return self._dispatcher.enqueue_retry(job.import_job_id or import_job_id, batch_size)
