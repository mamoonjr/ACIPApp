"""Identity domain security service interfaces."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class TokenPair:
    """Access and refresh token pair."""

    access_token: str
    refresh_token: str
    access_expires_at: datetime
    refresh_expires_at: datetime


@dataclass(frozen=True)
class AccessTokenClaims:
    """Decoded access token claims."""

    user_id: int
    tenant_id: int
    username: str
    roles: tuple[str, ...]
    permissions: tuple[str, ...]
    expires_at: datetime


class IPasswordHasher(ABC):
    """Password hashing contract."""

    @abstractmethod
    def hash(self, password: str) -> str:
        """Hash a plaintext password."""
        ...

    @abstractmethod
    def verify(self, password: str, password_hash: str) -> bool:
        """Verify password against hash."""
        ...


class ITokenService(ABC):
    """JWT token issuance and validation contract."""

    @abstractmethod
    def create_token_pair(
        self,
        user_id: int,
        tenant_id: int,
        username: str,
        roles: list[str],
        permissions: list[str],
    ) -> TokenPair:
        """Create access and refresh tokens."""
        ...

    @abstractmethod
    def decode_access_token(self, token: str) -> AccessTokenClaims:
        """Validate and decode access token."""
        ...

    @abstractmethod
    def hash_refresh_token(self, token: str) -> bytes:
        """Hash refresh token for storage."""
        ...
