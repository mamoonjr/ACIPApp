"""ETL domain service and repository interfaces."""

from abc import ABC, abstractmethod
from typing import Any

from acip.modules.etl.domain.entities.import_error import ImportError
from acip.modules.etl.domain.entities.import_job import ImportJob
from acip.modules.etl.domain.value_objects.phone_number import PhoneNumber
from acip.modules.etl.domain.value_objects.validation_result import ValidationResult


class IPhoneNormalizationService(ABC):
    """Normalize phone numbers to E.164 while preserving originals."""

    @abstractmethod
    def normalize(self, raw_number: str, default_region: str | None = None) -> PhoneNumber | None:
        """Parse and normalize a phone number. Returns None if invalid."""
        ...


class IRecordHashService(ABC):
    """Generate deterministic record hashes for deduplication."""

    @abstractmethod
    def hash_cdr(self, tenant_id: int, source_system: str, call_id: str, start_time: str) -> bytes:
        """Compute CDR deduplication hash."""
        ...

    @abstractmethod
    def hash_sms(
        self,
        tenant_id: int,
        source_system: str,
        sender: str,
        recipient: str,
        sent_date_time: str,
        body_hash: bytes,
    ) -> bytes:
        """Compute SMS deduplication hash."""
        ...

    @abstractmethod
    def hash_text(self, text: str) -> bytes:
        """Compute SHA-256 hash of text (e.g. SMS body)."""
        ...


class IRecordValidator(ABC):
    """Validate raw extracted records."""

    @abstractmethod
    def validate(self, row: dict[str, Any], row_number: int) -> ValidationResult:
        """Validate a single raw row."""
        ...


class IImportJobRepository(ABC):
    """Import job persistence."""

    @abstractmethod
    def get_by_id(self, import_job_id: int) -> ImportJob | None:
        ...

    @abstractmethod
    def add(self, job: ImportJob) -> ImportJob:
        ...

    @abstractmethod
    def update(self, job: ImportJob) -> ImportJob:
        ...


class IImportErrorRepository(ABC):
    """Import error persistence."""

    @abstractmethod
    def add(self, error: ImportError) -> ImportError:
        ...

    @abstractmethod
    def add_many(self, errors: list[ImportError]) -> None:
        ...

    @abstractmethod
    def list_pending_retry(self, import_job_id: int, limit: int) -> list[ImportError]:
        ...

    @abstractmethod
    def count_by_error_code(self, import_job_id: int) -> dict[str, int]:
        ...

    @abstractmethod
    def update(self, error: ImportError) -> ImportError:
        ...

    @abstractmethod
    def list_by_job(
        self,
        import_job_id: int,
        page: int,
        page_size: int,
    ) -> tuple[list[ImportError], int]:
        ...
