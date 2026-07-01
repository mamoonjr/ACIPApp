"""Stats refresh DTOs."""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum


class RefreshMode(StrEnum):
    """Materialized stats refresh scope."""

    INCREMENTAL = "incremental"
    FULL = "full"


@dataclass(frozen=True)
class StatsRefreshCommand:
    """Command to refresh materialized statistics."""

    tenant_id: int
    mode: RefreshMode = RefreshMode.INCREMENTAL
    lookback_days: int = 7
    from_date: date | None = None
    to_date: date | None = None


@dataclass(frozen=True)
class StatsRefreshResult:
    """Outcome of a materialized stats refresh run."""

    tenant_id: int
    mode: str
    from_date: date
    to_date: date
    relationships_upserted: int
    phone_daily_rows: int
    phone_monthly_rows: int
    relationship_stat_rows: int
    communication_stat_rows: int
    risk_stat_rows: int
    duration_seconds: float
    completed_at: datetime
    steps: dict[str, int] = field(default_factory=dict)
