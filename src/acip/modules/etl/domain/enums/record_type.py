"""Record types supported by the ETL engine."""

from enum import StrEnum


class RecordType(StrEnum):
    """Communication record type."""

    CDR = "CDR"
    SMS = "SMS"
