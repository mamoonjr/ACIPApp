"""CDR analytics API schemas."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class CdrCallSummarySchema(BaseModel):
    total_calls: int
    incoming_calls: int
    outgoing_calls: int
    average_duration_seconds: Decimal
    total_duration_seconds: int
    active_days: int
    communication_frequency_per_day: Decimal
    first_call_at: datetime | None = None
    last_call_at: datetime | None = None


class TopContactSchema(BaseModel):
    phone_id: int
    phone_number: str
    total_calls: int
    incoming_calls: int
    outgoing_calls: int
    total_duration_seconds: int
    relationship_score: Decimal
    last_contact_at: datetime | None = None


class HourlyActivitySchema(BaseModel):
    hour: int = Field(ge=0, le=23)
    total_calls: int
    incoming_calls: int
    outgoing_calls: int


class DailyActivitySchema(BaseModel):
    activity_date: date
    total_calls: int
    incoming_calls: int
    outgoing_calls: int
    total_duration_seconds: int


class MonthlyTrendSchema(BaseModel):
    year: int
    month: int = Field(ge=1, le=12)
    total_calls: int
    incoming_calls: int
    outgoing_calls: int
    average_duration_seconds: Decimal
    total_duration_seconds: int
    active_days: int
    trend_ratio: Decimal | None = None


class CommunicationPatternSchema(BaseModel):
    pattern_type: str
    description: str
    outbound_ratio: Decimal
    peak_hour: int | None = None
    weekday_ratio: Decimal
    confidence: Decimal


class CdrAnalyticsReportSchema(BaseModel):
    tenant_id: int
    phone_id: int | None = None
    from_date: date | None = None
    to_date: date | None = None
    summary: CdrCallSummarySchema
    top_contacts: list[TopContactSchema]
    hourly_activity: list[HourlyActivitySchema]
    daily_activity: list[DailyActivitySchema]
    monthly_trends: list[MonthlyTrendSchema]
    communication_pattern: CommunicationPatternSchema
    generated_at: datetime
    cache_hit: bool = False
