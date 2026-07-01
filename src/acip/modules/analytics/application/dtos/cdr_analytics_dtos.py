"""CDR analytics DTOs."""

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal


@dataclass(frozen=True)
class CdrAnalyticsQuery:
    """Scope for CDR analytics calculations."""

    tenant_id: int
    phone_id: int | None = None
    from_date: date | None = None
    to_date: date | None = None
    top_contacts_limit: int = 10


@dataclass(frozen=True)
class CdrCallSummary:
    """Core CDR call volume metrics."""

    total_calls: int
    incoming_calls: int
    outgoing_calls: int
    average_duration_seconds: Decimal
    total_duration_seconds: int
    active_days: int
    communication_frequency_per_day: Decimal
    first_call_at: datetime | None
    last_call_at: datetime | None


@dataclass(frozen=True)
class TopContactItem:
    """Ranked contact by CDR communication volume."""

    phone_id: int
    phone_number: str
    total_calls: int
    incoming_calls: int
    outgoing_calls: int
    total_duration_seconds: int
    relationship_score: Decimal
    last_contact_at: datetime | None


@dataclass(frozen=True)
class HourlyActivityItem:
    """Call count for an hour of day (0-23)."""

    hour: int
    total_calls: int
    incoming_calls: int
    outgoing_calls: int


@dataclass(frozen=True)
class DailyActivityItem:
    """Call count for a calendar day."""

    activity_date: date
    total_calls: int
    incoming_calls: int
    outgoing_calls: int
    total_duration_seconds: int


@dataclass(frozen=True)
class MonthlyTrendItem:
    """Monthly CDR trend bucket."""

    year: int
    month: int
    total_calls: int
    incoming_calls: int
    outgoing_calls: int
    average_duration_seconds: Decimal
    total_duration_seconds: int
    active_days: int
    trend_ratio: Decimal | None = None


@dataclass(frozen=True)
class CommunicationPattern:
    """Derived communication behavior profile."""

    pattern_type: str
    description: str
    outbound_ratio: Decimal
    peak_hour: int | None
    weekday_ratio: Decimal
    confidence: Decimal


@dataclass(frozen=True)
class CdrAnalyticsReport:
    """Complete CDR analytics report."""

    tenant_id: int
    phone_id: int | None
    from_date: date | None
    to_date: date | None
    summary: CdrCallSummary
    top_contacts: list[TopContactItem]
    hourly_activity: list[HourlyActivityItem]
    daily_activity: list[DailyActivityItem]
    monthly_trends: list[MonthlyTrendItem]
    communication_pattern: CommunicationPattern
    generated_at: datetime
    cache_hit: bool = False
