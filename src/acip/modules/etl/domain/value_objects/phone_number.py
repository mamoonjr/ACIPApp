"""Phone number value object for ETL normalization."""

from dataclasses import dataclass

from acip.shared_kernel.domain.base import ValueObject


@dataclass(frozen=True)
class PhoneNumber(ValueObject):
    """Normalized phone with preserved original."""

    original_number: str
    normalized_number: str
    international_format: str
    country_code: str | None = None
    national_number: str | None = None

    def _validate(self) -> None:
        if not self.original_number.strip():
            raise ValueError("original_number must not be empty")
        if not self.international_format.startswith("+"):
            raise ValueError("international_format must be E.164")
