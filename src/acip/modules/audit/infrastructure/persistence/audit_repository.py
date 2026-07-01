"""SQLAlchemy audit repository."""

from sqlalchemy.orm import Session

from acip.modules.audit.domain.repositories.interfaces import AuditEntry, IAuditRepository
from acip.shared_kernel.infrastructure.database.models.audit import AuditLogModel


class SqlAlchemyAuditRepository(IAuditRepository):
    """Append-only audit log repository."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, entry: AuditEntry) -> None:
        """Append an immutable audit record."""
        self._session.add(
            AuditLogModel(
                tenant_id=entry.tenant_id,
                user_id=entry.user_id,
                action=entry.action,
                entity_type=entry.entity_type,
                entity_id=entry.entity_id,
                old_values_json=entry.old_values_json,
                new_values_json=entry.new_values_json,
                ip_address=entry.ip_address,
                user_agent=entry.user_agent,
                correlation_id=entry.correlation_id,
                severity=entry.severity,
            )
        )
        self._session.flush()
