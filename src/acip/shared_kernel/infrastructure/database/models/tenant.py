"""Tenant ORM model."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from acip.shared_kernel.infrastructure.database.base import Base


class TenantModel(Base):
    """Enterprise tenant registry (v1: single default tenant)."""

    __tablename__ = "Tenants"

    tenant_id: Mapped[int] = mapped_column("TenantId", Integer, primary_key=True)
    tenant_code: Mapped[str] = mapped_column("TenantCode", String(50), nullable=False, unique=True)
    tenant_name: Mapped[str] = mapped_column("TenantName", String(200), nullable=False)
    is_active: Mapped[bool] = mapped_column("IsActive", Boolean, nullable=False, default=True)
    data_retention_days: Mapped[int] = mapped_column(
        "DataRetentionDays", Integer, nullable=False, default=365
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )
    updated_at: Mapped[datetime] = mapped_column(
        "UpdatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )
