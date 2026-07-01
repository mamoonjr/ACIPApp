"""SQLAlchemy user repository."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from acip.modules.identity.domain.entities.user import User
from acip.modules.identity.domain.repositories.interfaces import IUserRepository
from acip.shared_kernel.infrastructure.database.models.security import RoleModel, UserModel, UserRoleModel


class SqlAlchemyUserRepository(IUserRepository):
    """User repository backed by SQL Server via SQLAlchemy."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, user_id: int) -> User | None:
        """Find user by primary key."""
        model = self._session.get(UserModel, user_id)
        if model is None:
            return None
        return self._to_entity(model)

    def get_by_username(self, tenant_id: int, username: str) -> User | None:
        """Find user by tenant and username."""
        stmt = select(UserModel).where(
            UserModel.tenant_id == tenant_id,
            UserModel.username == username,
        )
        model = self._session.scalar(stmt)
        if model is None:
            return None
        return self._to_entity(model)

    def get_by_email(self, tenant_id: int, email: str) -> User | None:
        """Find user by tenant and email."""
        stmt = select(UserModel).where(
            UserModel.tenant_id == tenant_id,
            UserModel.email == email,
        )
        model = self._session.scalar(stmt)
        if model is None:
            return None
        return self._to_entity(model)

    def list_users(self, tenant_id: int) -> list[User]:
        """List all users for a tenant."""
        stmt = select(UserModel).where(UserModel.tenant_id == tenant_id)
        return [self._to_entity(m) for m in self._session.scalars(stmt).all()]

    def add(self, user: User) -> User:
        """Persist a new user."""
        model = UserModel(
            tenant_id=user.tenant_id,
            username=user.username,
            email=user.email,
            password_hash=user.password_hash,
            full_name=user.full_name,
            is_active=user.is_active,
            created_by_user_id=user.created_by_user_id,
        )
        self._session.add(model)
        self._session.flush()
        user.user_id = model.user_id
        return user

    def update(self, user: User) -> User:
        """Persist user changes."""
        if user.user_id is None:
            msg = "Cannot update user without user_id"
            raise ValueError(msg)
        model = self._session.get(UserModel, user.user_id)
        if model is None:
            msg = f"User {user.user_id} not found"
            raise ValueError(msg)
        model.email = user.email
        model.full_name = user.full_name
        model.is_active = user.is_active
        model.failed_login_count = user.failed_login_count
        model.locked_until = user.locked_until
        model.last_login_at = user.last_login_at
        model.password_hash = user.password_hash
        model.updated_at = datetime.now(UTC)
        self._session.flush()
        return user

    def get_role_names(self, user_id: int) -> list[str]:
        """Return role names assigned to user."""
        stmt = (
            select(RoleModel.role_name)
            .join(UserRoleModel, UserRoleModel.role_id == RoleModel.role_id)
            .where(UserRoleModel.user_id == user_id)
        )
        return list(self._session.scalars(stmt).all())

    def _to_entity(self, model: UserModel) -> User:
        roles = self.get_role_names(model.user_id)
        return User(
            user_id=model.user_id,
            tenant_id=model.tenant_id,
            username=model.username,
            email=model.email,
            password_hash=model.password_hash,
            full_name=model.full_name,
            is_active=model.is_active,
            failed_login_count=model.failed_login_count,
            locked_until=model.locked_until,
            last_login_at=model.last_login_at,
            created_by_user_id=model.created_by_user_id,
            role_names=roles,
        )
