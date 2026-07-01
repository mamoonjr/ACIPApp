"""Communication query DTOs."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class CdrListItem:
    """CDR summary for list views."""

    cdr_id: int
    call_id: str
    caller_number: str
    receiver_number: str
    start_time: datetime
    duration_seconds: int
    call_direction: str
    source_system: str


@dataclass(frozen=True)
class CdrDetail(CdrListItem):
    """CDR detail view."""

    end_time: datetime | None
    call_type: str | None
    call_result: str | None
    operator: str | None
    record_hash_hex: str


@dataclass(frozen=True)
class SmsListItem:
    """SMS summary for list views."""

    sms_id: int
    sender_number: str
    recipient_number: str
    sent_date_time: datetime
    message_direction: str
    character_count: int
    delivery_status: str | None
    message_body: str | None


@dataclass(frozen=True)
class PhoneListItem:
    """Phone registry list item."""

    phone_id: int
    original_number: str
    normalized_number: str
    international_format: str
    country_code: str | None
    label: str | None
    is_active: bool


@dataclass(frozen=True)
class CdrSearchFilters:
    """CDR query filters."""

    tenant_id: int
    caller_number: str | None = None
    receiver_number: str | None = None
    phone_id: int | None = None
    start_from: datetime | None = None
    start_to: datetime | None = None
    call_direction: str | None = None


@dataclass(frozen=True)
class SmsSearchFilters:
    """SMS query filters."""

    tenant_id: int
    sender_number: str | None = None
    recipient_number: str | None = None
    phone_id: int | None = None
    sent_from: datetime | None = None
    sent_to: datetime | None = None


@dataclass(frozen=True)
class PhoneSearchFilters:
    """Phone search filters."""

    tenant_id: int
    query: str | None = None
    international_format: str | None = None
    is_active: bool | None = True
