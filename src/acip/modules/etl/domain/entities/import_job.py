"""Import job domain entity."""

from dataclasses import dataclass, field
from datetime import datetime

from acip.modules.etl.domain.enums.import_status import ImportStatus
from acip.modules.etl.domain.enums.record_type import RecordType
from acip.modules.etl.domain.enums.source_type import SourceType


@dataclass
class ImportJob:
    """ETL import job aggregate."""

    tenant_id: int
    job_name: str
    record_type: RecordType
    source_type: SourceType
    plugin_id: str
    source_location: str | None = None
    import_job_id: int | None = None
    status: ImportStatus = ImportStatus.PENDING
    total_records: int = 0
    success_count: int = 0
    failed_count: int = 0
    skipped_count: int = 0
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_by_user_id: int | None = None

    def mark_running(self, started_at: datetime) -> None:
        """Transition job to RUNNING."""
        self.status = ImportStatus.RUNNING
        self.started_at = started_at

    def mark_completed(self, completed_at: datetime) -> None:
        """Transition job to COMPLETED."""
        self.status = ImportStatus.COMPLETED
        self.completed_at = completed_at

    def mark_failed(self, completed_at: datetime) -> None:
        """Transition job to FAILED."""
        self.status = ImportStatus.FAILED
        self.completed_at = completed_at

    @property
    def success_rate_percent(self) -> float:
        """Calculate success rate for data quality reporting."""
        if self.total_records == 0:
            return 0.0
        return round(self.success_count / self.total_records * 100.0, 4)
