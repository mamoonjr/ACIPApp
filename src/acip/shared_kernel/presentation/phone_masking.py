"""Phone number masking for RBAC-restricted views."""


def mask_phone_number(number: str) -> str:
    """Mask a phone number preserving country prefix and last 3 digits."""
    cleaned = number.strip()
    if len(cleaned) <= 4:
        return "****"
    visible_prefix = cleaned[:4]
    visible_suffix = cleaned[-3:]
    masked_len = max(len(cleaned) - len(visible_prefix) - len(visible_suffix), 3)
    return f"{visible_prefix}{'*' * masked_len}{visible_suffix}"
