"""Pure CDR scoring and pattern classification logic."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from acip.modules.analytics.application.dtos.cdr_analytics_dtos import (
    CommunicationPattern,
    HourlyActivityItem,
)


@dataclass(frozen=True)
class _PatternInput:
    total_calls: int
    incoming_calls: int
    outgoing_calls: int
    hourly_activity: list[HourlyActivityItem]
    daily_activity_dates: list[date]


def calculate_relationship_score(
    total_calls: int,
    incoming_calls: int,
    outgoing_calls: int,
    total_duration_seconds: int,
) -> Decimal:
    """Compute normalized relationship strength score in [0, 1]."""
    if total_calls <= 0:
        return Decimal("0")

    volume_factor = min(Decimal(total_calls) / Decimal("100"), Decimal("1"))
    duration_factor = min(Decimal(total_duration_seconds) / Decimal("36000"), Decimal("1"))
    mutual_calls = min(incoming_calls, outgoing_calls)
    mutual_factor = (
        Decimal("1")
        if mutual_calls > 0 and incoming_calls > 0 and outgoing_calls > 0
        else Decimal("0.5")
    )

    score = (volume_factor * Decimal("0.5") + duration_factor * Decimal("0.2") + mutual_factor * Decimal("0.3"))
    return score.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def calculate_communication_frequency(total_calls: int, active_days: int) -> Decimal:
    """Average calls per active day."""
    if active_days <= 0:
        return Decimal("0")
    return (Decimal(total_calls) / Decimal(active_days)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def classify_communication_pattern(data: _PatternInput) -> CommunicationPattern:
    """Classify communication behavior from activity distributions."""
    total = data.total_calls
    if total == 0:
        return CommunicationPattern(
            pattern_type="NO_ACTIVITY",
            description="No CDR activity in the selected period",
            outbound_ratio=Decimal("0"),
            peak_hour=None,
            weekday_ratio=Decimal("0"),
            confidence=Decimal("1.0"),
        )

    outbound_ratio = (Decimal(data.outgoing_calls) / Decimal(total)).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )

    peak_hour: int | None = None
    peak_calls = 0
    for item in data.hourly_activity:
        if item.total_calls > peak_calls:
            peak_calls = item.total_calls
            peak_hour = item.hour

    weekday_calls = 0
    for activity_date in data.daily_activity_dates:
        if activity_date.weekday() < 5:
            weekday_calls += 1
    weekday_ratio = (
        Decimal(weekday_calls) / Decimal(len(data.daily_activity_dates))
        if data.daily_activity_dates
        else Decimal("0")
    ).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    business_hour_calls = sum(
        item.total_calls for item in data.hourly_activity if 8 <= item.hour <= 18
    )
    business_ratio = Decimal(business_hour_calls) / Decimal(total)

    if business_ratio >= Decimal("0.6"):
        pattern_type = "BUSINESS_HOURS"
        description = "Majority of calls occur during business hours (08:00-18:00)"
        confidence = business_ratio
    elif outbound_ratio >= Decimal("0.7"):
        pattern_type = "OUTBOUND_DOMINANT"
        description = "Predominantly outgoing calls"
        confidence = outbound_ratio
    elif outbound_ratio <= Decimal("0.3"):
        pattern_type = "INBOUND_DOMINANT"
        description = "Predominantly incoming calls"
        confidence = Decimal("1") - outbound_ratio
    elif peak_hour is not None and peak_hour >= 18:
        pattern_type = "EVENING_HEAVY"
        description = "Peak activity occurs in evening hours"
        confidence = Decimal(peak_calls) / Decimal(total)
    else:
        pattern_type = "BALANCED"
        description = "Mixed inbound/outbound with distributed activity"
        confidence = Decimal("0.7")

    return CommunicationPattern(
        pattern_type=pattern_type,
        description=description,
        outbound_ratio=outbound_ratio,
        peak_hour=peak_hour,
        weekday_ratio=weekday_ratio,
        confidence=min(confidence, Decimal("1")).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
    )


def pattern_input_from_metrics(
    total_calls: int,
    incoming_calls: int,
    outgoing_calls: int,
    hourly_activity: list[HourlyActivityItem],
    daily_activity_dates: list[date],
) -> _PatternInput:
    """Build pattern classifier input."""
    return _PatternInput(
        total_calls=total_calls,
        incoming_calls=incoming_calls,
        outgoing_calls=outgoing_calls,
        hourly_activity=hourly_activity,
        daily_activity_dates=daily_activity_dates,
    )
