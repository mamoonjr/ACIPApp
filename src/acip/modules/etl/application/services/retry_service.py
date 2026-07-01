"""Retry failed import records."""

import json
from datetime import UTC, datetime
from typing import Any

from acip.modules.etl.application.dtos.import_dtos import BatchResult
from acip.modules.etl.application.services.etl_pipeline import EtlPipeline
from acip.modules.etl.domain.services.interfaces import IImportErrorRepository, IImportJobRepository
from acip.shared_kernel.domain.exceptions import NotFoundError


class RetryService:
    """Re-process failed rows stored in ImportErrors."""

    def __init__(
        self,
        job_repository: IImportJobRepository,
        error_repository: IImportErrorRepository,
        pipeline: EtlPipeline,
    ) -> None:
        self._jobs = job_repository
        self._errors = error_repository
        self._pipeline = pipeline

    def retry_batch(self, import_job_id: int, batch_size: int = 500) -> BatchResult:
        """Retry up to batch_size failed records for a job."""
        job = self._jobs.get_by_id(import_job_id)
        if job is None:
            raise NotFoundError("ImportJob", import_job_id)

        pending = self._errors.list_pending_retry(import_job_id, batch_size)
        aggregate = BatchResult()

        for error in pending:
            if not error.raw_payload:
                error.retry_count += 1
                self._errors.update(error)
                aggregate = BatchResult(
                    processed=aggregate.processed + 1,
                    success=aggregate.success,
                    failed=aggregate.failed + 1,
                    skipped=aggregate.skipped,
                )
                continue

            row: dict[str, Any] = json.loads(error.raw_payload)
            row_number = error.row_number or 1
            result = self._pipeline._process_batch(job, [row], row_number - 1)
            error.retry_count += 1

            if result.success > 0:
                error.resolved_at = datetime.now(UTC)
                job.success_count += result.success
                job.failed_count = max(0, job.failed_count - 1)
            elif result.skipped > 0:
                error.resolved_at = datetime.now(UTC)
                job.skipped_count += result.skipped
                job.failed_count = max(0, job.failed_count - 1)

            self._errors.update(error)
            self._jobs.update(job)

            aggregate = BatchResult(
                processed=aggregate.processed + result.processed,
                success=aggregate.success + result.success,
                failed=aggregate.failed + result.failed,
                skipped=aggregate.skipped + result.skipped,
            )

        return aggregate
