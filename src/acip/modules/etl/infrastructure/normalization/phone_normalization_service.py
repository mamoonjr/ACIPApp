"""Phone normalization using the phonenumbers library."""

import phonenumbers
from phonenumbers import NumberParseException

from acip.modules.etl.domain.services.interfaces import IPhoneNormalizationService
from acip.modules.etl.domain.value_objects.phone_number import PhoneNumber


class PhoneNormalizationService(IPhoneNormalizationService):
    """Parse and normalize phone numbers to E.164."""

    def normalize(self, raw_number: str, default_region: str | None = None) -> PhoneNumber | None:
        """Parse raw number; return None if unparseable."""
        cleaned = raw_number.strip()
        if not cleaned:
            return None
        try:
            parsed = phonenumbers.parse(cleaned, default_region)
        except NumberParseException:
            return None
        if not phonenumbers.is_possible_number(parsed):
            return None
        e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
        national = phonenumbers.format_number(
            parsed, phonenumbers.PhoneNumberFormat.NATIONAL
        ).replace(" ", "")
        country_code = str(parsed.country_code) if parsed.country_code else None
        return PhoneNumber(
            original_number=raw_number,
            normalized_number=national,
            international_format=e164,
            country_code=country_code,
            national_number=str(parsed.national_number) if parsed.national_number else None,
        )
