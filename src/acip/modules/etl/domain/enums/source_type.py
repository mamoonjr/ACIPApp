"""Import source types."""

from enum import StrEnum


class SourceType(StrEnum):
    """Data source format."""

    CSV = "CSV"
    EXCEL = "EXCEL"
    SQLSERVER = "SQLSERVER"
