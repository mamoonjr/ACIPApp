"""Build lookup variants for raw phone number input."""

from __future__ import annotations

import re


def phone_number_variants(raw: str) -> list[str]:
    """Return normalized search keys for registry lookup."""
    cleaned = raw.strip()
    if not cleaned:
        return []

    digits = re.sub(r"\D", "", cleaned)
    variants: set[str] = {cleaned, digits}

    if cleaned.startswith("+"):
        variants.add(cleaned)
    if digits:
        variants.add(f"+{digits}")

    if digits.startswith("962"):
        national = digits[3:]
        variants.add(f"+962{national}")
        variants.add(f"0{national}" if national else digits)
    elif digits.startswith("0") and len(digits) > 1:
        variants.add(f"+962{digits[1:]}")
    elif digits.startswith("7") and len(digits) <= 9:
        padded = digits.ljust(9, "0") if len(digits) < 9 else digits
        variants.add(f"+962{padded}")

    return [value for value in variants if value]
