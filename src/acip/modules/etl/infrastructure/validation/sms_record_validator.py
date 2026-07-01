"""SMS record validation rules."""

from datetime import datetime
from typing import Any

from acip.modules.etl.domain.services.interfaces import IRecordValidator
from acip.modules.etl.domain.value_objects.validation_result import ValidationResult

_REQUIRED_FIELDS = ("sender_number", "recipient_number", "sent_date_time")


class SmsRecordValidator(IRecordValidator):
    """Validate raw SMS rows from plugins."""

    def validate(self, row: dict[str, Any], row_number: int) -> ValidationResult:
        """Validate required fields and basic types."""
        errors: list[str] = []
        normalized = {k.lower().strip(): v for k, v in row.items() if k}

        for field in _REQUIRED_FIELDS:
            value = normalized.get(field)
            if value is None or str(value).strip() == "":
                errors.append(f"Row {row_number}: missing required field '{field}'")

        sent_raw = normalized.get("sent_date_time")
        if sent_raw is not None and str(sent_raw).strip():
            try:
                datetime.fromisoformat(str(sent_raw).replace("Z", "+00:00"))
            except ValueError:
                errors.append(f"Row {row_number}: invalid sent_date_time format")

        sender = normalized.get("sender_number", "")
        recipient = normalized.get("recipient_number", "")
        if sender and recipient and str(sender).strip() == str(recipient).strip():
            errors.append(f"Row {row_number}: sender and recipient must differ")

        if errors:
            return ValidationResult.fail("; ".join(errors))
        return ValidationResult.ok()
