"""Validation result value object."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of record validation."""

    is_valid: bool
    errors: tuple[str, ...] = field(default_factory=tuple)
    error_code: str = "VALIDATION_ERROR"

    @classmethod
    def ok(cls) -> "ValidationResult":
        """Create a successful validation result."""
        return cls(is_valid=True)

    @classmethod
    def fail(cls, message: str, code: str = "VALIDATION_ERROR") -> "ValidationResult":
        """Create a failed validation result."""
        return cls(is_valid=False, errors=(message,), error_code=code)
