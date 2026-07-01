"""SQLAlchemy declarative base and mixins."""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Integer, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """SQLAlchemy declarative base for all ACIP ORM models."""


class TimestampMixin:
    """Created/updated timestamp columns for auditable entities."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.sysutcdatetime(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        server_default=func.sysutcdatetime(),
    )


class TenantScopedMixin:
    """Tenant identifier for future multi-tenancy support."""

    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)
