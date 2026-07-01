"""SQLAlchemy role repository."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from acip.modules.identity.domain.repositories.interfaces import IRoleRepository
from acip.shared_kernel.infrastructure.database.models.security import (
    PermissionModel,
    RoleModel,
    RolePermissionModel,
    UserRoleModel,
)


class SqlAlchemyRoleRepository(IRoleRepository):
    """Role and permission repository."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_role_id_by_name(self, tenant_id: int, role_name: str) -> int | None:
        """Resolve role ID by name."""
        stmt = select(RoleModel.role_id).where(
            RoleModel.tenant_id == tenant_id,
            RoleModel.role_name == role_name,
        )
        return self._session.scalar(stmt)

    def assign_role(self, user_id: int, role_id: int, assigned_by: int | None) -> None:
        """Assign role to user if not already assigned."""
        exists = self._session.scalar(
            select(UserRoleModel.user_id).where(
                UserRoleModel.user_id == user_id,
                UserRoleModel.role_id == role_id,
            )
        )
        if exists is not None:
            return
        self._session.add(
            UserRoleModel(user_id=user_id, role_id=role_id, assigned_by_user_id=assigned_by)
        )
        self._session.flush()

    def get_permissions_for_user(self, user_id: int) -> list[str]:
        """Return effective permission codes for user."""
        stmt = (
            select(PermissionModel.permission_code)
            .join(RolePermissionModel, RolePermissionModel.permission_id == PermissionModel.permission_id)
            .join(UserRoleModel, UserRoleModel.role_id == RolePermissionModel.role_id)
            .where(UserRoleModel.user_id == user_id)
            .distinct()
        )
        return list(self._session.scalars(stmt).all())
