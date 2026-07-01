"""Immutable audit log ORM model."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from acip.shared_kernel.infrastructure.database.base import Base
from acip.shared_kernel.infrastructure.database.naming import fk, tenant_fk


class AuditLogModel(Base):
    """Append-only audit trail — partitioned by CreatedAtUtc."""

    __tablename__ = "AuditLog"

    audit_log_id: Mapped[int] = mapped_column(
        "AuditLogId", BigInteger, primary_key=True, autoincrement=True
    )
    tenant_id: Mapped[int] = tenant_fk()
    user_id: Mapped[int | None] = mapped_column(
        "UserId", Integer, ForeignKey(fk("Users", "UserId")), nullable=True
    )
    action: Mapped[str] = mapped_column("Action", String(100), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column("EntityType", String(100), nullable=False, index=True)
    entity_id: Mapped[str | None] = mapped_column("EntityId", String(100), nullable=True)
    old_values_json: Mapped[str | None] = mapped_column("OldValuesJson", Text, nullable=True)
    new_values_json: Mapped[str | None] = mapped_column("NewValuesJson", Text, nullable=True)
    ip_address: Mapped[str | None] = mapped_column("IpAddress", String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column("UserAgent", String(500), nullable=True)
    correlation_id: Mapped[UUID | None] = mapped_column("CorrelationId", Uuid, nullable=True, index=True)
    severity: Mapped[str] = mapped_column("Severity", String(20), nullable=False, default="INFO")
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAtUtc",
        DateTime(timezone=True),
        nullable=False,
        server_default=func.sysutcdatetime(),
        index=True,
    )
