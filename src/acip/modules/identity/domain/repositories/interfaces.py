"""Identity domain repository interfaces."""

from abc import ABC, abstractmethod

from acip.modules.identity.domain.entities.refresh_token import RefreshToken
from acip.modules.identity.domain.entities.user import User


class IUserRepository(ABC):
    """User persistence contract."""

    @abstractmethod
    def get_by_id(self, user_id: int) -> User | None:
        """Find user by primary key."""
        ...

    @abstractmethod
    def get_by_username(self, tenant_id: int, username: str) -> User | None:
        """Find user by tenant and username."""
        ...

    @abstractmethod
    def get_by_email(self, tenant_id: int, email: str) -> User | None:
        """Find user by tenant and email."""
        ...

    @abstractmethod
    def list_users(self, tenant_id: int) -> list[User]:
        """List all users for a tenant."""
        ...

    @abstractmethod
    def add(self, user: User) -> User:
        """Persist a new user."""
        ...

    @abstractmethod
    def update(self, user: User) -> User:
        """Persist user changes."""
        ...

    @abstractmethod
    def get_role_names(self, user_id: int) -> list[str]:
        """Return role names assigned to user."""
        ...


class IRefreshTokenRepository(ABC):
    """Refresh token persistence contract."""

    @abstractmethod
    def add(self, token: RefreshToken) -> RefreshToken:
        """Store a new refresh token."""
        ...

    @abstractmethod
    def get_by_hash(self, token_hash: bytes) -> RefreshToken | None:
        """Find token by hash."""
        ...

    @abstractmethod
    def revoke(self, refresh_token_id: int, replaced_by_id: int | None = None) -> None:
        """Revoke a refresh token."""
        ...

    @abstractmethod
    def revoke_all_for_user(self, user_id: int) -> None:
        """Revoke all active tokens for a user."""
        ...


class IRoleRepository(ABC):
    """Role and permission lookup contract."""

    @abstractmethod
    def get_role_id_by_name(self, tenant_id: int, role_name: str) -> int | None:
        """Resolve role ID by name."""
        ...

    @abstractmethod
    def assign_role(self, user_id: int, role_id: int, assigned_by: int | None) -> None:
        """Assign role to user."""
        ...

    @abstractmethod
    def get_permissions_for_user(self, user_id: int) -> list[str]:
        """Return effective permission codes for user."""
        ...
