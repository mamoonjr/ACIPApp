"""User domain entity."""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class User:
    """Application user aggregate root."""

    tenant_id: int
    username: str
    email: str
    password_hash: str
    user_id: int | None = None
    full_name: str | None = None
    is_active: bool = True
    failed_login_count: int = 0
    locked_until: datetime | None = None
    last_login_at: datetime | None = None
    created_by_user_id: int | None = None
    role_names: list[str] = field(default_factory=list)

    def is_locked(self, now: datetime) -> bool:
        """Return True if the account is currently locked."""
        return self.locked_until is not None and self.locked_until > now

    def has_role(self, role_name: str) -> bool:
        """Return True if user has the given role."""
        return role_name in self.role_names
