"""Authentication application DTOs."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class LoginCommand:
    """Login request command."""

    username: str
    password: str
    tenant_id: int
    ip_address: str | None = None
    user_agent: str | None = None


@dataclass(frozen=True)
class LoginResult:
    """Successful login result."""

    access_token: str
    refresh_token: str
    token_type: str
    access_expires_at: datetime
    refresh_expires_at: datetime


@dataclass(frozen=True)
class RefreshCommand:
    """Token refresh command."""

    refresh_token: str
    ip_address: str | None = None
    user_agent: str | None = None


@dataclass(frozen=True)
class LogoutCommand:
    """Logout command."""

    refresh_token: str
    user_id: int
    tenant_id: int
    ip_address: str | None = None
    user_agent: str | None = None


@dataclass(frozen=True)
class CurrentUserDTO:
    """Current authenticated user profile."""

    user_id: int
    tenant_id: int
    username: str
    email: str
    full_name: str | None
    roles: list[str]
    permissions: list[str]
