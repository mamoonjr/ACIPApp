"""Security ORM models — users, roles, permissions."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    SmallInteger,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from acip.shared_kernel.infrastructure.database.base import Base
from acip.shared_kernel.infrastructure.database.naming import fk, tenant_fk


class UserModel(Base):
    """Application user account."""

    __tablename__ = "Users"

    user_id: Mapped[int] = mapped_column("UserId", Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = tenant_fk()
    username: Mapped[str] = mapped_column("Username", String(100), nullable=False)
    email: Mapped[str] = mapped_column("Email", String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column("PasswordHash", String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column("FullName", String(200), nullable=True)
    is_active: Mapped[bool] = mapped_column("IsActive", Boolean, nullable=False, default=True)
    failed_login_count: Mapped[int] = mapped_column(
        "FailedLoginCount", SmallInteger, nullable=False, default=0
    )
    locked_until: Mapped[datetime | None] = mapped_column(
        "LockedUntilUtc", DateTime(timezone=True), nullable=True
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        "LastLoginAtUtc", DateTime(timezone=True), nullable=True
    )
    created_by_user_id: Mapped[int | None] = mapped_column(
        "CreatedByUserId", Integer, ForeignKey(fk("Users", "UserId")), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )
    updated_at: Mapped[datetime] = mapped_column(
        "UpdatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class RoleModel(Base):
    """RBAC role definition."""

    __tablename__ = "Roles"

    role_id: Mapped[int] = mapped_column("RoleId", Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = tenant_fk()
    role_name: Mapped[str] = mapped_column("RoleName", String(50), nullable=False)
    description: Mapped[str | None] = mapped_column("Description", String(500), nullable=True)
    is_system_role: Mapped[bool] = mapped_column("IsSystemRole", Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class PermissionModel(Base):
    """Fine-grained permission definition."""

    __tablename__ = "Permissions"

    permission_id: Mapped[int] = mapped_column(
        "PermissionId", Integer, primary_key=True, autoincrement=True
    )
    permission_code: Mapped[str] = mapped_column("PermissionCode", String(100), nullable=False, unique=True)
    resource_name: Mapped[str] = mapped_column("ResourceName", String(100), nullable=False)
    action_name: Mapped[str] = mapped_column("ActionName", String(50), nullable=False)
    description: Mapped[str | None] = mapped_column("Description", String(500), nullable=True)


class UserRoleModel(Base):
    """User-to-role assignment (M:N junction)."""

    __tablename__ = "UserRoles"

    user_id: Mapped[int] = mapped_column(
        "UserId", Integer, ForeignKey(fk("Users", "UserId")), primary_key=True
    )
    role_id: Mapped[int] = mapped_column(
        "RoleId", Integer, ForeignKey(fk("Roles", "RoleId")), primary_key=True
    )
    assigned_at: Mapped[datetime] = mapped_column(
        "AssignedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )
    assigned_by_user_id: Mapped[int | None] = mapped_column(
        "AssignedByUserId", Integer, ForeignKey(fk("Users", "UserId")), nullable=True
    )


class RolePermissionModel(Base):
    """Role-to-permission grant (M:N junction)."""

    __tablename__ = "RolePermissions"

    role_id: Mapped[int] = mapped_column(
        "RoleId", Integer, ForeignKey(fk("Roles", "RoleId")), primary_key=True
    )
    permission_id: Mapped[int] = mapped_column(
        "PermissionId", Integer, ForeignKey(fk("Permissions", "PermissionId")), primary_key=True
    )
    granted_at: Mapped[datetime] = mapped_column(
        "GrantedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class RefreshTokenModel(Base):
    """Rotating refresh token storage (hashed)."""

    __tablename__ = "RefreshTokens"

    refresh_token_id: Mapped[int] = mapped_column(
        "RefreshTokenId", BigInteger, primary_key=True, autoincrement=True
    )
    user_id: Mapped[int] = mapped_column(
        "UserId", Integer, ForeignKey(fk("Users", "UserId")), nullable=False, index=True
    )
    token_hash: Mapped[bytes] = mapped_column("TokenHash", LargeBinary(64), nullable=False, unique=True)
    issued_at: Mapped[datetime] = mapped_column(
        "IssuedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )
    expires_at: Mapped[datetime] = mapped_column("ExpiresAtUtc", DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(
        "RevokedAtUtc", DateTime(timezone=True), nullable=True
    )
    replaced_by_token_id: Mapped[int | None] = mapped_column(
        "ReplacedByTokenId",
        BigInteger,
        ForeignKey(fk("RefreshTokens", "RefreshTokenId")),
        nullable=True,
    )
    created_by_ip: Mapped[str | None] = mapped_column("CreatedByIp", String(45), nullable=True)
