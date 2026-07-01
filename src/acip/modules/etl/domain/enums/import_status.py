"""Import job lifecycle statuses."""

from enum import StrEnum


class ImportStatus(StrEnum):
    """ETL job status."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
