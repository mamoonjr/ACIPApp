"""CDR record validation rules."""

from datetime import datetime
from typing import Any

from acip.modules.etl.domain.services.interfaces import IRecordValidator
from acip.modules.etl.domain.value_objects.validation_result import ValidationResult

_REQUIRED_FIELDS = ("call_id", "caller_number", "receiver_number", "start_time")


class CdrRecordValidator(IRecordValidator):
    """Validate raw CDR rows from plugins."""

    def validate(self, row: dict[str, Any], row_number: int) -> ValidationResult:
        """Validate required fields and basic types."""
        errors: list[str] = []
        normalized = {k.lower().strip(): v for k, v in row.items() if k}

        for field in _REQUIRED_FIELDS:
            value = normalized.get(field)
            if value is None or str(value).strip() == "":
                errors.append(f"Row {row_number}: missing required field '{field}'")

        start_raw = normalized.get("start_time")
        if start_raw is not None and str(start_raw).strip():
            if not self._is_parseable_datetime(str(start_raw)):
                errors.append(f"Row {row_number}: invalid start_time format")

        caller = normalized.get("caller_number", "")
        receiver = normalized.get("receiver_number", "")
        if caller and receiver and str(caller).strip() == str(receiver).strip():
            errors.append(f"Row {row_number}: caller and receiver must differ")

        if errors:
            return ValidationResult.fail("; ".join(errors))
        return ValidationResult.ok()

    def _is_parseable_datetime(self, value: str) -> bool:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S.%f"):
            try:
                datetime.strptime(value[:26], fmt)
                return True
            except ValueError:
                continue
        try:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
            return True
        except ValueError:
            return False
