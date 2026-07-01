"""Investigation query DTOs."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal


@dataclass(frozen=True)
class CounterpartyCallRecord:
    """Single call between owner phone and counterparty."""

    cdr_id: int
    event_time: datetime
    call_kind: str
    duration_seconds: int


@dataclass(frozen=True)
class CounterpartySmsRecord:
    """Single SMS between owner phone and counterparty."""

    sms_id: int
    event_time: datetime
    direction: str
    message_body: str | None


@dataclass(frozen=True)
class CounterpartyProfile:
    """Relationship profile for one counterparty from an owner phone's perspective."""

    owner_phone_id: int
    counterparty_phone_id: int
    counterparty_number: str
    counterparty_label: str | None
    total_calls: int
    total_sms: int
    relationship_strength_score: Decimal
    relationship_strength_percent: int
    last_contact_at: datetime | None
    calls: tuple[CounterpartyCallRecord, ...]
    sms_messages: tuple[CounterpartySmsRecord, ...]


@dataclass(frozen=True)
class TimelineEvent:
    """Unified communication event on a phone timeline."""

    event_id: str
    event_type: str
    direction: str
    counterparty_number: str
    caller_number: str
    receiver_number: str
    event_time: datetime
    summary: str
    source_id: int
    duration_seconds: int | None = None
    message_body: str | None = None


@dataclass(frozen=True)
class RelationshipItem:
    """Phone pair relationship summary."""

    relationship_id: int
    phone_a_id: int
    phone_b_id: int
    peer_phone_id: int
    peer_number: str
    peer_label: str | None
    total_calls: int
    total_sms: int
    total_call_duration_seconds: int
    relationship_strength_score: Decimal
    first_contact_at: datetime | None
    last_contact_at: datetime | None


@dataclass(frozen=True)
class RiskIndicatorItem:
    """Risk indicator for investigation."""

    risk_indicator_id: int
    source_type: str
    source_id: int
    related_phone_number: str | None
    indicator_type: str
    risk_score: Decimal
    severity: str
    confidence_score: Decimal
    explanation: str
    created_at: datetime


@dataclass(frozen=True)
class RiskStatisticsItem:
    """Aggregated risk statistics."""

    statistic_id: int
    phone_id: int | None
    relationship_id: int | None
    risk_score: Decimal
    anomaly_count: int
    high_risk_indicator_count: int
    period_start: date | None
    period_end: date | None
