"""CDR analytics repository port."""

from abc import ABC, abstractmethod

from acip.modules.analytics.application.dtos.cdr_analytics_dtos import (
    CdrAnalyticsQuery,
    CdrCallSummary,
    DailyActivityItem,
    HourlyActivityItem,
    MonthlyTrendItem,
    TopContactItem,
)


class ICdrAnalyticsRepository(ABC):
    """Read-side CDR analytics aggregations."""

    @abstractmethod
    async def get_call_summary(self, query: CdrAnalyticsQuery) -> CdrCallSummary:
        ...

    @abstractmethod
    async def get_top_contacts(self, query: CdrAnalyticsQuery) -> list[TopContactItem]:
        ...

    @abstractmethod
    async def get_hourly_activity(self, query: CdrAnalyticsQuery) -> list[HourlyActivityItem]:
        ...

    @abstractmethod
    async def get_daily_activity(self, query: CdrAnalyticsQuery) -> list[DailyActivityItem]:
        ...

    @abstractmethod
    async def get_monthly_trends(self, query: CdrAnalyticsQuery) -> list[MonthlyTrendItem]:
        ...
