"""Communication API schemas."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class CdrListItemSchema(BaseModel):
    cdr_id: int
    call_id: str
    caller_number: str
    receiver_number: str
    start_time: datetime
    duration_seconds: int
    call_direction: str
    source_system: str


class CdrDetailSchema(CdrListItemSchema):
    end_time: datetime | None
    call_type: str | None
    call_result: str | None
    operator: str | None
    record_hash_hex: str


class SmsListItemSchema(BaseModel):
    sms_id: int
    sender_number: str
    recipient_number: str
    sent_date_time: datetime
    message_direction: str
    character_count: int
    delivery_status: str | None
    message_body: str | None = None


class PhoneListItemSchema(BaseModel):
    phone_id: int
    original_number: str
    normalized_number: str
    international_format: str
    country_code: str | None
    label: str | None
    is_active: bool
