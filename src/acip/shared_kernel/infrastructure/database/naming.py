"""SQL Server PascalCase column naming convention for ORM ↔ DDL alignment.

Python attributes remain snake_case; database columns use PascalCase per ACIP v2.
"""

from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, func
from sqlalchemy.orm import Mapped, mapped_column


def fk(table: str, column: str) -> str:
    """Build a ForeignKey reference string."""
    return f"{table}.{column}"


def pk_int(name: str, **kwargs: Any) -> Mapped[int]:
    """Integer primary key column."""
    return mapped_column(name, Integer, primary_key=True, autoincrement=True, **kwargs)  # type: ignore[return-value]


def pk_bigint(name: str, **kwargs: Any) -> Mapped[int]:
    """BigInteger primary key column."""
    return mapped_column(name, BigInteger, primary_key=True, autoincrement=True, **kwargs)  # type: ignore[return-value]


def tenant_fk() -> Mapped[int]:
    """Standard TenantId foreign key."""
    return mapped_column(  # type: ignore[return-value]
        "TenantId",
        Integer,
        ForeignKey(fk("Tenants", "TenantId")),
        nullable=False,
        index=True,
    )


def created_at_col() -> Mapped[Any]:
    """CreatedAtUtc timestamp column."""
    return mapped_column(  # type: ignore[return-value]
        "CreatedAtUtc",
        DateTime(timezone=True),
        nullable=False,
        server_default=func.sysutcdatetime(),
    )


def updated_at_col() -> Mapped[Any]:
    """UpdatedAtUtc timestamp column."""
    return mapped_column(  # type: ignore[return-value]
        "UpdatedAtUtc",
        DateTime(timezone=True),
        nullable=False,
        server_default=func.sysutcdatetime(),
    )
