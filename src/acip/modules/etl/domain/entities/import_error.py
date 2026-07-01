"""Import error domain entity."""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class ImportError:
    """Failed import row for retry and reporting."""

    import_job_id: int
    error_code: str
    error_message: str
    import_error_id: int | None = None
    row_number: int | None = None
    external_id: str | None = None
    raw_payload: str | None = None
    retry_count: int = 0
    max_retries: int = 3
    next_retry_at: datetime | None = None
    resolved_at: datetime | None = None

    @property
    def can_retry(self) -> bool:
        """Return True if error is eligible for retry."""
        return self.resolved_at is None and self.retry_count < self.max_retries
