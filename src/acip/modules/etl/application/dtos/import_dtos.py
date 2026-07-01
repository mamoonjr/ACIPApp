"""ETL application DTOs."""

from dataclasses import dataclass, field
from datetime import datetime

from acip.modules.etl.domain.enums.record_type import RecordType
from acip.modules.etl.domain.enums.source_type import SourceType


@dataclass(frozen=True)
class StartImportCommand:
    """Command to start a new import job."""

    tenant_id: int
    job_name: str
    record_type: RecordType
    source_type: SourceType
    plugin_id: str
    source_location: str
    source_options: dict[str, str] = field(default_factory=dict)
    created_by_user_id: int | None = None


@dataclass(frozen=True)
class BatchResult:
    """Statistics from processing one batch."""

    processed: int = 0
    success: int = 0
    failed: int = 0
    skipped: int = 0


@dataclass(frozen=True)
class DataQualityReport:
    """Aggregated import quality metrics."""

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
