"""Data quality report builder."""

from acip.modules.etl.application.dtos.import_dtos import DataQualityReport
from acip.modules.etl.domain.services.interfaces import IImportErrorRepository, IImportJobRepository
from acip.shared_kernel.domain.exceptions import NotFoundError


class DataQualityReportService:
    """Build data quality reports from import job statistics."""

    def __init__(
        self,
        job_repository: IImportJobRepository,
        error_repository: IImportErrorRepository,
    ) -> None:
        self._jobs = job_repository
        self._errors = error_repository

    def build(self, import_job_id: int) -> DataQualityReport:
        """Generate data quality report for an import job."""
        job = self._jobs.get_by_id(import_job_id)
        if job is None:
            raise NotFoundError("ImportJob", import_job_id)

        duration: float | None = None
        if job.started_at and job.completed_at:
            duration = (job.completed_at - job.started_at).total_seconds()

        return DataQualityReport(
            import_job_id=import_job_id,
            record_type=job.record_type.value,
            status=job.status.value,
            total_records=job.total_records,
            success_count=job.success_count,
            failed_count=job.failed_count,
            skipped_count=job.skipped_count,
            success_rate_percent=job.success_rate_percent,
            error_breakdown=self._errors.count_by_error_code(import_job_id),
            duration_seconds=duration,
            started_at=job.started_at,
            completed_at=job.completed_at,
        )
