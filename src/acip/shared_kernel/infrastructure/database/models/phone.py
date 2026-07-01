"""Phone ORM model with normalization fields."""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from acip.shared_kernel.infrastructure.database.base import Base
from acip.shared_kernel.infrastructure.database.naming import fk, tenant_fk
from acip.shared_kernel.infrastructure.database.types import Nvarchar


class PhoneModel(Base):
    """Normalized phone registry — original values are never overwritten."""

    __tablename__ = "Phones"

    phone_id: Mapped[int] = mapped_column("PhoneId", BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = tenant_fk()
    original_number: Mapped[str] = mapped_column("OriginalNumber", String(50), nullable=False)
    normalized_number: Mapped[str] = mapped_column(
        "NormalizedNumber", String(20), nullable=False, index=True
    )
    international_format: Mapped[str] = mapped_column(
        "InternationalFormat", String(20), nullable=False, index=True
    )
    country_code: Mapped[str | None] = mapped_column("CountryCode", String(5), nullable=True)
    national_number: Mapped[str | None] = mapped_column("NationalNumber", String(20), nullable=True)
    operator: Mapped[str | None] = mapped_column("Operator", Nvarchar(100), nullable=True)
    display_name: Mapped[str | None] = mapped_column("DisplayName", Nvarchar(200), nullable=True)
    label: Mapped[str | None] = mapped_column("Label", Nvarchar(100), nullable=True)
    is_active: Mapped[bool] = mapped_column("IsActive", Boolean, nullable=False, default=True)
    first_seen_at: Mapped[datetime | None] = mapped_column(
        "FirstSeenAtUtc", DateTime(timezone=True), nullable=True
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(
        "LastSeenAtUtc", DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )
    updated_at: Mapped[datetime] = mapped_column(
        "UpdatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )
