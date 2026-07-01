"""Bulk load port interfaces — implemented by infrastructure loaders."""

from abc import ABC, abstractmethod
from typing import Set

from acip.modules.etl.domain.value_objects.staging_records import RawCdrRecord, RawSmsRecord


class IPhoneResolver(ABC):
    """Resolve or create phone IDs in batch."""

    @abstractmethod
    def resolve(self, tenant_id: int, original: str, normalized: str, e164: str) -> int:
        """Return PhoneId for normalized number."""
        ...


class ICdrBulkLoader(ABC):
    """High-throughput CDR insert."""

    @abstractmethod
    def load(self, records: list[RawCdrRecord]) -> int:
        """Insert records; return count inserted."""
        ...

    @abstractmethod
    def existing_hashes(self, tenant_id: int, hashes: Set[bytes]) -> Set[bytes]:
        """Return subset of hashes already in database."""
        ...


class ISmsBulkLoader(ABC):
    """High-throughput SMS insert."""

    @abstractmethod
    def load(self, records: list[RawSmsRecord]) -> int:
        """Insert records; return count inserted."""
        ...

    @abstractmethod
    def existing_hashes(self, tenant_id: int, hashes: Set[bytes]) -> Set[bytes]:
        """Return subset of hashes already in database."""
        ...
