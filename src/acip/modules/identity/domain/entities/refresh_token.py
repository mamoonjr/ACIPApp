"""Refresh token domain entity."""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class RefreshToken:
    """Rotating refresh token record."""

    user_id: int
    token_hash: bytes
    expires_at: datetime
    refresh_token_id: int | None = None
    issued_at: datetime | None = None
    revoked_at: datetime | None = None
    replaced_by_token_id: int | None = None
    created_by_ip: str | None = None

    @property
    def is_active(self) -> bool:
        """Return True if token is not revoked and not expired."""
        if self.revoked_at is not None:
            return False
        return datetime.now(self.expires_at.tzinfo) < self.expires_at
