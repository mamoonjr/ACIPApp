"""Import API request/response schemas."""

from datetime import datetime

from pydantic import BaseModel, Field

from acip.modules.etl.domain.enums.record_type import RecordType
from acip.modules.etl.domain.enums.source_type import SourceType


class StartImportRequest(BaseModel):
    """Request body to start a new import job."""

    job_name: str = Field(min_length=1, max_length=200)
    record_type: RecordType
    source_type: SourceType
    plugin_id: str = Field(min_length=1, max_length=100)
    source_location: str = Field(min_length=1, max_length=1000)
    source_options: dict[str, str] = Field(default_factory=dict)


class ImportJobResponse(BaseModel):
    """Import job status snapshot."""

    import_job_id: int
    tenant_id: int
    job_name: str
    record_type: str
    source_type: str
    plugin_id: str
    source_location: str | None
    status: str
    total_records: int
    success_count: int
    failed_count: int
    skipped_count: int
    success_rate_percent: float
    started_at: datetime | None
    completed_at: datetime | None
    created_by_user_id: int | None
    celery_task_id: str | None = None


class ImportStatsResponse(BaseModel):
    """Import job counters."""

    import_job_id: int
    status: str
    total_records: int
    success_count: int
    failed_count: int
    skipped_count: int
    success_rate_percent: float


class DataQualityReportResponse(BaseModel):
    """Data quality metrics for an import job."""

    import_job_id: int
    record_type: str
    status: str
    total_records: int
    success_count: int
    failed_count: int
    skipped_count: int
    success_rate_percent: float
    error_breakdown: dict[str, int]
    duration_seconds: float | None
    started_at: datetime | None
    completed_at: datetime | None


class ImportErrorResponse(BaseModel):
    """Single import error row."""

    import_error_id: int
    import_job_id: int
    row_number: int | None
    external_id: str | None
    error_code: str
    error_message: str
    retry_count: int
    max_retries: int
    resolved_at: datetime | None


class RetryImportRequest(BaseModel):
    """Request to retry failed import records."""

    batch_size: int = Field(default=500, ge=1, le=5000)


class RetryImportResponse(BaseModel):
    """Acknowledgement of enqueued retry task."""

    import_job_id: int
    celery_task_id: str
    batch_size: int
