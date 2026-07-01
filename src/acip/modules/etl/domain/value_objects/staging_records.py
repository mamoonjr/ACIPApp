"""Staging records before persistence."""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal


@dataclass
class RawCdrRecord:
    """Validated and normalized CDR ready for bulk load."""

    tenant_id: int
    call_id: str
    source_system: str
    caller_number: str
    receiver_number: str
    caller_phone_id: int
    receiver_phone_id: int
    start_time: datetime
    record_hash: bytes
    end_time: datetime | None = None
    duration_seconds: int = 0
    call_direction: str = "UNKNOWN"
    call_type: str | None = None
    call_result: str | None = None
    release_cause: str | None = None
    termination_reason: str | None = None
    imsi: str | None = None
    imei: str | None = None
    msisdn: str | None = None
    cell_id: str | None = None
    lac_tac: str | None = None
    mcc: str | None = None
    mnc: str | None = None
    operator: str | None = None
    network_technology: str | None = None
    roaming_flag: bool = False
    international_flag: bool = False
    origin_country: str | None = None
    destination_country: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    switch_id: str | None = None
    gateway_id: str | None = None
    route_id: str | None = None
    trunk_id: str | None = None
    external_id: str | None = None
    import_batch_id: int | None = None
    extended_attributes: str | None = None


@dataclass
class RawSmsRecord:
    """Validated and normalized SMS ready for bulk load."""

    tenant_id: int
    source_system: str
    sender_number: str
    recipient_number: str
    sender_phone_id: int
    recipient_phone_id: int
    sent_date_time: datetime
    body_hash: bytes
    record_hash: bytes
    message_direction: str = "UNKNOWN"
    message_body: str | None = None
    is_body_encrypted: bool = False
    character_count: int = 0
    segment_count: int = 1
    delivery_status: str | None = None
    conversation_id: str | None = None
    external_id: str | None = None
    import_batch_id: int | None = None
    extended_attributes: str | None = None
