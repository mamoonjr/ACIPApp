"""Optional application-layer field encryption interface.

Encryption is disabled by default. Enable via FIELD_ENCRYPTION_ENABLED=true
without changing application code paths.
"""

from abc import ABC, abstractmethod

from acip.config.settings import Settings


class IFieldEncryptionService(ABC):
    """Contract for encrypting and decrypting sensitive field values."""

    @abstractmethod
    def encrypt(self, plaintext: str) -> str:
        """Encrypt a plaintext string for database storage."""
        ...

    @abstractmethod
    def decrypt(self, ciphertext: str) -> str:
        """Decrypt a ciphertext string from database storage."""
        ...

    @property
    @abstractmethod
    def is_enabled(self) -> bool:
        """Return True when field encryption is active."""
        ...


class NoOpFieldEncryptionService(IFieldEncryptionService):
    """Pass-through encryption service used when encryption is disabled."""

    @property
    def is_enabled(self) -> bool:
        return False

    def encrypt(self, plaintext: str) -> str:
        return plaintext

    def decrypt(self, ciphertext: str) -> str:
        return ciphertext


class FernetFieldEncryptionService(IFieldEncryptionService):
    """Fernet-based field encryption for sensitive deployments."""

    def __init__(self, key: bytes) -> None:
        from cryptography.fernet import Fernet

        self._fernet = Fernet(key)

    @property
    def is_enabled(self) -> bool:
        return True

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt(self, ciphertext: str) -> str:
        return self._fernet.decrypt(ciphertext.encode()).decode()


def create_field_encryption_service(settings: Settings) -> IFieldEncryptionService:
    """Factory that returns the appropriate encryption service from settings."""
    if not settings.field_encryption_enabled:
        return NoOpFieldEncryptionService()

    if settings.field_encryption_key is None:
        msg = "FIELD_ENCRYPTION_KEY is required when FIELD_ENCRYPTION_ENABLED=true"
        raise ValueError(msg)

    key = settings.field_encryption_key.get_secret_value().encode()
    return FernetFieldEncryptionService(key)
