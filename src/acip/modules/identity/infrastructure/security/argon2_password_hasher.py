"""Argon2id password hasher implementation."""

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from acip.modules.identity.domain.services.interfaces import IPasswordHasher


class Argon2PasswordHasher(IPasswordHasher):
    """Argon2id password hashing per OWASP recommendations."""

    def __init__(self) -> None:
        self._hasher = PasswordHasher(
            time_cost=3,
            memory_cost=65536,
            parallelism=4,
            hash_len=32,
            salt_len=16,
        )

    def hash(self, password: str) -> str:
        """Hash a plaintext password using Argon2id."""
        return self._hasher.hash(password)

    def verify(self, password: str, password_hash: str) -> bool:
        """Verify password against stored Argon2id hash."""
        try:
            return self._hasher.verify(password_hash, password)
        except VerifyMismatchError:
            return False
