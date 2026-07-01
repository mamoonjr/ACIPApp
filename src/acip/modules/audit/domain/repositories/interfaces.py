"""Audit repository interface."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class AuditEntry:
    """Audit log entry to persist."""

    tenant_id: int
    action: str
    entity_type: str
    user_id: int | None = None
    entity_id: str | None = None
    old_values_json: str | None = None
    new_values_json: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    correlation_id: UUID | None = None
    severity: str = "INFO"


class IAuditRepository(ABC):
    """Audit log persistence contract."""

    @abstractmethod
    def append(self, entry: AuditEntry) -> None:
        """Append an immutable audit record."""
        ...
