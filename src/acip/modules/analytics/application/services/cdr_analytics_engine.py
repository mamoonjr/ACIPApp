"""CDR Analytics Engine — orchestrates metrics, scoring, and caching."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from decimal import Decimal

from redis.asyncio import Redis

from acip.modules.analytics.application.dtos.cdr_analytics_dtos import (
    CdrAnalyticsQuery,
    CdrAnalyticsReport,
    CdrCallSummary,
    CommunicationPattern,
    DailyActivityItem,
    HourlyActivityItem,
    MonthlyTrendItem,
    TopContactItem,
)
from acip.modules.analytics.application.ports.cdr_analytics_ports import ICdrAnalyticsRepository
from acip.modules.analytics.domain.services.cdr_scoring import (
    classify_communication_pattern,
    pattern_input_from_metrics,
)

_CACHE_PREFIX = "acip:cdr_analytics"
_CACHE_TTL_SECONDS = 300


class CdrAnalyticsEngine:
    """Production CDR analytics service."""

    def __init__(
        self,
        repository: ICdrAnalyticsRepository,
        redis: Redis | None = None,
        cache_ttl_seconds: int = _CACHE_TTL_SECONDS,
    ) -> None:
        self._repository = repository
        self._redis = redis
        self._cache_ttl = cache_ttl_seconds

    def _cache_key(self, query: CdrAnalyticsQuery) -> str:
        phone = str(query.phone_id) if query.phone_id is not None else "tenant"
        from_d = query.from_date.isoformat() if query.from_date else "none"
        to_d = query.to_date.isoformat() if query.to_date else "none"
        return f"{_CACHE_PREFIX}:{query.tenant_id}:{phone}:{from_d}:{to_d}:{query.top_contacts_limit}"

    async def get_call_summary(self, query: CdrAnalyticsQuery) -> CdrCallSummary:
        return await self._repository.get_call_summary(query)

    async def get_top_contacts(self, query: CdrAnalyticsQuery) -> list[TopContactItem]:
        return await self._repository.get_top_contacts(query)

    async def get_hourly_activity(self, query: CdrAnalyticsQuery) -> list[HourlyActivityItem]:
        return await self._repository.get_hourly_activity(query)

    async def get_daily_activity(self, query: CdrAnalyticsQuery) -> list[DailyActivityItem]:
        return await self._repository.get_daily_activity(query)

    async def get_monthly_trends(self, query: CdrAnalyticsQuery) -> list[MonthlyTrendItem]:
        return await self._repository.get_monthly_trends(query)

    async def get_communication_pattern(self, query: CdrAnalyticsQuery) -> CommunicationPattern:
        summary = await self._repository.get_call_summary(query)
        hourly = await self._repository.get_hourly_activity(query)
        daily = await self._repository.get_daily_activity(query)
        return classify_communication_pattern(
            pattern_input_from_metrics(
                summary.total_calls,
                summary.incoming_calls,
                summary.outgoing_calls,
                hourly,
                [item.activity_date for item in daily],
            )
        )

    async def build_report(self, query: CdrAnalyticsQuery, use_cache: bool = True) -> CdrAnalyticsReport:
        """Build full CDR analytics report with optional Redis cache."""
        if use_cache and self._redis is not None:
            cached = await self._redis.get(self._cache_key(query))
            if cached:
                return self._deserialize_report(cached, cache_hit=True)

        summary, top_contacts, hourly, daily, monthly = await self._fetch_all(query)
        pattern = classify_communication_pattern(
            pattern_input_from_metrics(
                summary.total_calls,
                summary.incoming_calls,
                summary.outgoing_calls,
                hourly,
                [item.activity_date for item in daily],
            )
        )
        report = CdrAnalyticsReport(
            tenant_id=query.tenant_id,
            phone_id=query.phone_id,
            from_date=query.from_date,
            to_date=query.to_date,
            summary=summary,
            top_contacts=top_contacts,
            hourly_activity=hourly,
            daily_activity=daily,
            monthly_trends=monthly,
            communication_pattern=pattern,
            generated_at=datetime.now(timezone.utc),
            cache_hit=False,
        )

        if use_cache and self._redis is not None:
            await self._redis.setex(self._cache_key(query), self._cache_ttl, self._serialize_report(report))

        return report

    async def _fetch_all(
        self, query: CdrAnalyticsQuery
    ) -> tuple[
        CdrCallSummary,
        list[TopContactItem],
        list[HourlyActivityItem],
        list[DailyActivityItem],
        list[MonthlyTrendItem],
    ]:
        summary = await self._repository.get_call_summary(query)
        top_contacts = await self._repository.get_top_contacts(query)
        hourly = await self._repository.get_hourly_activity(query)
        daily = await self._repository.get_daily_activity(query)
        monthly = await self._repository.get_monthly_trends(query)
        return summary, top_contacts, hourly, daily, monthly

    def _serialize_report(self, report: CdrAnalyticsReport) -> str:
        return json.dumps(self._report_to_dict(report), default=str)

    def _deserialize_report(self, payload: str | bytes, cache_hit: bool) -> CdrAnalyticsReport:
        data = json.loads(payload)
        summary = data["summary"]
        return CdrAnalyticsReport(
            tenant_id=data["tenant_id"],
            phone_id=data.get("phone_id"),
            from_date=data.get("from_date"),
            to_date=data.get("to_date"),
            summary=CdrCallSummary(
                total_calls=summary["total_calls"],
                incoming_calls=summary["incoming_calls"],
                outgoing_calls=summary["outgoing_calls"],
                average_duration_seconds=Decimal(str(summary["average_duration_seconds"])),
                total_duration_seconds=summary["total_duration_seconds"],
                active_days=summary["active_days"],
                communication_frequency_per_day=Decimal(str(summary["communication_frequency_per_day"])),
                first_call_at=summary.get("first_call_at"),
                last_call_at=summary.get("last_call_at"),
            ),
            top_contacts=[
                TopContactItem(
                    phone_id=item["phone_id"],
                    phone_number=item["phone_number"],
                    total_calls=item["total_calls"],
                    incoming_calls=item["incoming_calls"],
                    outgoing_calls=item["outgoing_calls"],
                    total_duration_seconds=item["total_duration_seconds"],
                    relationship_score=Decimal(str(item["relationship_score"])),
                    last_contact_at=item.get("last_contact_at"),
                )
                for item in data["top_contacts"]
            ],
            hourly_activity=[
                HourlyActivityItem(**item) for item in data["hourly_activity"]
            ],
            daily_activity=[
                DailyActivityItem(
                    activity_date=date.fromisoformat(item["activity_date"])
                    if isinstance(item["activity_date"], str)
                    else item["activity_date"],
                    total_calls=item["total_calls"],
                    incoming_calls=item["incoming_calls"],
                    outgoing_calls=item["outgoing_calls"],
                    total_duration_seconds=item["total_duration_seconds"],
                )
                for item in data["daily_activity"]
            ],
            monthly_trends=[
                MonthlyTrendItem(
                    year=item["year"],
                    month=item["month"],
                    total_calls=item["total_calls"],
                    incoming_calls=item["incoming_calls"],
                    outgoing_calls=item["outgoing_calls"],
                    average_duration_seconds=Decimal(str(item["average_duration_seconds"])),
                    total_duration_seconds=item["total_duration_seconds"],
                    active_days=item["active_days"],
                    trend_ratio=Decimal(str(item["trend_ratio"])) if item.get("trend_ratio") else None,
                )
                for item in data["monthly_trends"]
            ],
            communication_pattern=CommunicationPattern(
                pattern_type=data["communication_pattern"]["pattern_type"],
                description=data["communication_pattern"]["description"],
                outbound_ratio=Decimal(str(data["communication_pattern"]["outbound_ratio"])),
                peak_hour=data["communication_pattern"].get("peak_hour"),
                weekday_ratio=Decimal(str(data["communication_pattern"]["weekday_ratio"])),
                confidence=Decimal(str(data["communication_pattern"]["confidence"])),
            ),
            generated_at=datetime.fromisoformat(data["generated_at"]),
            cache_hit=cache_hit,
        )

    def _report_to_dict(self, report: CdrAnalyticsReport) -> dict:
        return {
            "tenant_id": report.tenant_id,
            "phone_id": report.phone_id,
            "from_date": report.from_date.isoformat() if report.from_date else None,
            "to_date": report.to_date.isoformat() if report.to_date else None,
            "summary": {
                "total_calls": report.summary.total_calls,
                "incoming_calls": report.summary.incoming_calls,
                "outgoing_calls": report.summary.outgoing_calls,
                "average_duration_seconds": str(report.summary.average_duration_seconds),
                "total_duration_seconds": report.summary.total_duration_seconds,
                "active_days": report.summary.active_days,
                "communication_frequency_per_day": str(report.summary.communication_frequency_per_day),
                "first_call_at": report.summary.first_call_at.isoformat() if report.summary.first_call_at else None,
                "last_call_at": report.summary.last_call_at.isoformat() if report.summary.last_call_at else None,
            },
            "top_contacts": [
                {
                    "phone_id": c.phone_id,
                    "phone_number": c.phone_number,
                    "total_calls": c.total_calls,
                    "incoming_calls": c.incoming_calls,
                    "outgoing_calls": c.outgoing_calls,
                    "total_duration_seconds": c.total_duration_seconds,
                    "relationship_score": str(c.relationship_score),
                    "last_contact_at": c.last_contact_at.isoformat() if c.last_contact_at else None,
                }
                for c in report.top_contacts
            ],
            "hourly_activity": [item.__dict__ for item in report.hourly_activity],
            "daily_activity": [
                {**item.__dict__, "activity_date": item.activity_date.isoformat()}
                for item in report.daily_activity
            ],
            "monthly_trends": [
                {
                    "year": m.year,
                    "month": m.month,
                    "total_calls": m.total_calls,
                    "incoming_calls": m.incoming_calls,
                    "outgoing_calls": m.outgoing_calls,
                    "average_duration_seconds": str(m.average_duration_seconds),
                    "total_duration_seconds": m.total_duration_seconds,
                    "active_days": m.active_days,
                    "trend_ratio": str(m.trend_ratio) if m.trend_ratio is not None else None,
                }
                for m in report.monthly_trends
            ],
            "communication_pattern": {
                "pattern_type": report.communication_pattern.pattern_type,
                "description": report.communication_pattern.description,
                "outbound_ratio": str(report.communication_pattern.outbound_ratio),
                "peak_hour": report.communication_pattern.peak_hour,
                "weekday_ratio": str(report.communication_pattern.weekday_ratio),
                "confidence": str(report.communication_pattern.confidence),
            },
            "generated_at": report.generated_at.isoformat(),
        }
