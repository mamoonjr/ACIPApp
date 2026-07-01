"""Async SQL Server CDR analytics aggregations."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from acip.modules.analytics.application.dtos.cdr_analytics_dtos import (
    CdrAnalyticsQuery,
    CdrCallSummary,
    DailyActivityItem,
    HourlyActivityItem,
    MonthlyTrendItem,
    TopContactItem,
)
from acip.modules.analytics.application.ports.cdr_analytics_ports import ICdrAnalyticsRepository
from acip.modules.analytics.domain.services.cdr_scoring import (
    calculate_communication_frequency,
    calculate_relationship_score,
)


class AsyncCdrAnalyticsRepository(ICdrAnalyticsRepository):
    """Production CDR analytics queries optimized for partitioned Cdr table."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _date_bounds(
        self, from_date: date | None, to_date: date | None
    ) -> tuple[datetime | None, datetime | None]:
        from_ts = (
            datetime.combine(from_date, time.min, tzinfo=timezone.utc) if from_date else None
        )
        to_ts_exclusive = (
            datetime.combine(to_date + timedelta(days=1), time.min, tzinfo=timezone.utc)
            if to_date
            else None
        )
        return from_ts, to_ts_exclusive

    def _bind_params(self, query: CdrAnalyticsQuery) -> dict:
        from_ts, to_ts_exclusive = self._date_bounds(query.from_date, query.to_date)
        return {
            "tenant_id": query.tenant_id,
            "phone_id": query.phone_id,
            "from_ts": from_ts,
            "to_ts_exclusive": to_ts_exclusive,
            "top_limit": query.top_contacts_limit,
        }

    async def get_call_summary(self, query: CdrAnalyticsQuery) -> CdrCallSummary:
        params = self._bind_params(query)
        if query.phone_id is not None:
            sql = text(
                """
                SELECT
                    COUNT(*) AS total_calls,
                    SUM(CASE WHEN c.ReceiverPhoneId = :phone_id THEN 1 ELSE 0 END) AS incoming_calls,
                    SUM(CASE WHEN c.CallerPhoneId = :phone_id THEN 1 ELSE 0 END) AS outgoing_calls,
                    AVG(CAST(c.DurationSeconds AS FLOAT)) AS avg_duration,
                    SUM(c.DurationSeconds) AS total_duration,
                    COUNT(DISTINCT CAST(c.StartTime AS DATE)) AS active_days,
                    MIN(c.StartTime) AS first_call_at,
                    MAX(c.StartTime) AS last_call_at
                FROM Cdr c
                WHERE c.TenantId = :tenant_id
                  AND (c.CallerPhoneId = :phone_id OR c.ReceiverPhoneId = :phone_id)
                  AND (:from_ts IS NULL OR c.StartTime >= :from_ts)
                  AND (:to_ts_exclusive IS NULL OR c.StartTime < :to_ts_exclusive)
                """
            )
        else:
            sql = text(
                """
                SELECT
                    COUNT(*) AS total_calls,
                    SUM(CASE WHEN UPPER(c.CallDirection) IN ('INBOUND', 'IN') THEN 1 ELSE 0 END) AS incoming_calls,
                    SUM(CASE WHEN UPPER(c.CallDirection) IN ('OUTBOUND', 'OUT') THEN 1 ELSE 0 END) AS outgoing_calls,
                    AVG(CAST(c.DurationSeconds AS FLOAT)) AS avg_duration,
                    SUM(c.DurationSeconds) AS total_duration,
                    COUNT(DISTINCT CAST(c.StartTime AS DATE)) AS active_days,
                    MIN(c.StartTime) AS first_call_at,
                    MAX(c.StartTime) AS last_call_at
                FROM Cdr c
                WHERE c.TenantId = :tenant_id
                  AND (:from_ts IS NULL OR c.StartTime >= :from_ts)
                  AND (:to_ts_exclusive IS NULL OR c.StartTime < :to_ts_exclusive)
                """
            )

        row = (await self._session.execute(sql, params)).mappings().one()
        total_calls = int(row["total_calls"] or 0)
        active_days = int(row["active_days"] or 0)
        avg_raw = row["avg_duration"]
        avg_duration = Decimal(str(avg_raw)) if avg_raw is not None else Decimal("0")

        return CdrCallSummary(
            total_calls=total_calls,
            incoming_calls=int(row["incoming_calls"] or 0),
            outgoing_calls=int(row["outgoing_calls"] or 0),
            average_duration_seconds=avg_duration.quantize(Decimal("0.01")),
            total_duration_seconds=int(row["total_duration"] or 0),
            active_days=active_days,
            communication_frequency_per_day=calculate_communication_frequency(total_calls, active_days),
            first_call_at=row["first_call_at"],
            last_call_at=row["last_call_at"],
        )

    async def get_top_contacts(self, query: CdrAnalyticsQuery) -> list[TopContactItem]:
        if query.phone_id is None:
            return []

        params = self._bind_params(query)
        sql = text(
            """
            SELECT
                counterparty_id,
                counterparty_number,
                SUM(call_count) AS total_calls,
                SUM(incoming_calls) AS incoming_calls,
                SUM(outgoing_calls) AS outgoing_calls,
                SUM(total_duration_seconds) AS total_duration_seconds,
                MAX(last_contact_at) AS last_contact_at
            FROM (
                SELECT
                    c.ReceiverPhoneId AS counterparty_id,
                    c.ReceiverNumber AS counterparty_number,
                    COUNT(*) AS call_count,
                    0 AS incoming_calls,
                    COUNT(*) AS outgoing_calls,
                    SUM(c.DurationSeconds) AS total_duration_seconds,
                    MAX(c.StartTime) AS last_contact_at
                FROM Cdr c
                WHERE c.TenantId = :tenant_id
                  AND c.CallerPhoneId = :phone_id
                  AND (:from_ts IS NULL OR c.StartTime >= :from_ts)
                  AND (:to_ts_exclusive IS NULL OR c.StartTime < :to_ts_exclusive)
                GROUP BY c.ReceiverPhoneId, c.ReceiverNumber

                UNION ALL

                SELECT
                    c.CallerPhoneId,
                    c.CallerNumber,
                    COUNT(*),
                    COUNT(*),
                    0,
                    SUM(c.DurationSeconds),
                    MAX(c.StartTime)
                FROM Cdr c
                WHERE c.TenantId = :tenant_id
                  AND c.ReceiverPhoneId = :phone_id
                  AND (:from_ts IS NULL OR c.StartTime >= :from_ts)
                  AND (:to_ts_exclusive IS NULL OR c.StartTime < :to_ts_exclusive)
                GROUP BY c.CallerPhoneId, c.CallerNumber
            ) contacts
            GROUP BY counterparty_id, counterparty_number
            ORDER BY total_calls DESC
            OFFSET 0 ROWS FETCH NEXT :top_limit ROWS ONLY
            """
        )
        rows = (await self._session.execute(sql, params)).mappings().all()
        items: list[TopContactItem] = []
        for row in rows:
            total = int(row["total_calls"] or 0)
            incoming = int(row["incoming_calls"] or 0)
            outgoing = int(row["outgoing_calls"] or 0)
            duration = int(row["total_duration_seconds"] or 0)
            items.append(
                TopContactItem(
                    phone_id=int(row["counterparty_id"]),
                    phone_number=str(row["counterparty_number"]),
                    total_calls=total,
                    incoming_calls=incoming,
                    outgoing_calls=outgoing,
                    total_duration_seconds=duration,
                    relationship_score=calculate_relationship_score(total, incoming, outgoing, duration),
                    last_contact_at=row["last_contact_at"],
                )
            )
        return items

    async def get_hourly_activity(self, query: CdrAnalyticsQuery) -> list[HourlyActivityItem]:
        params = self._bind_params(query)
        if query.phone_id is not None:
            phone_filter = "AND (c.CallerPhoneId = :phone_id OR c.ReceiverPhoneId = :phone_id)"
            incoming_expr = "SUM(CASE WHEN c.ReceiverPhoneId = :phone_id THEN 1 ELSE 0 END)"
            outgoing_expr = "SUM(CASE WHEN c.CallerPhoneId = :phone_id THEN 1 ELSE 0 END)"
        else:
            phone_filter = ""
            incoming_expr = "SUM(CASE WHEN UPPER(c.CallDirection) IN ('INBOUND', 'IN') THEN 1 ELSE 0 END)"
            outgoing_expr = "SUM(CASE WHEN UPPER(c.CallDirection) IN ('OUTBOUND', 'OUT') THEN 1 ELSE 0 END)"

        sql = text(
            f"""
            SELECT
                DATEPART(HOUR, c.StartTime) AS hour_of_day,
                COUNT(*) AS total_calls,
                {incoming_expr} AS incoming_calls,
                {outgoing_expr} AS outgoing_calls
            FROM Cdr c
            WHERE c.TenantId = :tenant_id
              {phone_filter}
              AND (:from_ts IS NULL OR c.StartTime >= :from_ts)
              AND (:to_ts_exclusive IS NULL OR c.StartTime < :to_ts_exclusive)
            GROUP BY DATEPART(HOUR, c.StartTime)
            ORDER BY hour_of_day
            """
        )
        rows = (await self._session.execute(sql, params)).mappings().all()
        by_hour = {int(row["hour_of_day"]): row for row in rows}
        return [
            HourlyActivityItem(
                hour=hour,
                total_calls=int(by_hour[hour]["total_calls"]) if hour in by_hour else 0,
                incoming_calls=int(by_hour[hour]["incoming_calls"]) if hour in by_hour else 0,
                outgoing_calls=int(by_hour[hour]["outgoing_calls"]) if hour in by_hour else 0,
            )
            for hour in range(24)
        ]

    async def get_daily_activity(self, query: CdrAnalyticsQuery) -> list[DailyActivityItem]:
        params = self._bind_params(query)
        if query.phone_id is not None:
            phone_filter = "AND (c.CallerPhoneId = :phone_id OR c.ReceiverPhoneId = :phone_id)"
            incoming_expr = "SUM(CASE WHEN c.ReceiverPhoneId = :phone_id THEN 1 ELSE 0 END)"
            outgoing_expr = "SUM(CASE WHEN c.CallerPhoneId = :phone_id THEN 1 ELSE 0 END)"
        else:
            phone_filter = ""
            incoming_expr = "SUM(CASE WHEN UPPER(c.CallDirection) IN ('INBOUND', 'IN') THEN 1 ELSE 0 END)"
            outgoing_expr = "SUM(CASE WHEN UPPER(c.CallDirection) IN ('OUTBOUND', 'OUT') THEN 1 ELSE 0 END)"

        sql = text(
            f"""
            SELECT
                CAST(c.StartTime AS DATE) AS activity_date,
                COUNT(*) AS total_calls,
                {incoming_expr} AS incoming_calls,
                {outgoing_expr} AS outgoing_calls,
                SUM(c.DurationSeconds) AS total_duration_seconds
            FROM Cdr c
            WHERE c.TenantId = :tenant_id
              {phone_filter}
              AND (:from_ts IS NULL OR c.StartTime >= :from_ts)
              AND (:to_ts_exclusive IS NULL OR c.StartTime < :to_ts_exclusive)
            GROUP BY CAST(c.StartTime AS DATE)
            ORDER BY activity_date
            """
        )
        rows = (await self._session.execute(sql, params)).mappings().all()
        return [
            DailyActivityItem(
                activity_date=row["activity_date"],
                total_calls=int(row["total_calls"] or 0),
                incoming_calls=int(row["incoming_calls"] or 0),
                outgoing_calls=int(row["outgoing_calls"] or 0),
                total_duration_seconds=int(row["total_duration_seconds"] or 0),
            )
            for row in rows
        ]

    async def get_monthly_trends(self, query: CdrAnalyticsQuery) -> list[MonthlyTrendItem]:
        params = self._bind_params(query)
        if query.phone_id is not None:
            phone_filter = "AND (c.CallerPhoneId = :phone_id OR c.ReceiverPhoneId = :phone_id)"
            incoming_expr = "SUM(CASE WHEN c.ReceiverPhoneId = :phone_id THEN 1 ELSE 0 END)"
            outgoing_expr = "SUM(CASE WHEN c.CallerPhoneId = :phone_id THEN 1 ELSE 0 END)"
        else:
            phone_filter = ""
            incoming_expr = "SUM(CASE WHEN UPPER(c.CallDirection) IN ('INBOUND', 'IN') THEN 1 ELSE 0 END)"
            outgoing_expr = "SUM(CASE WHEN UPPER(c.CallDirection) IN ('OUTBOUND', 'OUT') THEN 1 ELSE 0 END)"

        sql = text(
            f"""
            SELECT
                YEAR(c.StartTime) AS trend_year,
                MONTH(c.StartTime) AS trend_month,
                COUNT(*) AS total_calls,
                {incoming_expr} AS incoming_calls,
                {outgoing_expr} AS outgoing_calls,
                AVG(CAST(c.DurationSeconds AS FLOAT)) AS avg_duration,
                SUM(c.DurationSeconds) AS total_duration_seconds,
                COUNT(DISTINCT CAST(c.StartTime AS DATE)) AS active_days
            FROM Cdr c
            WHERE c.TenantId = :tenant_id
              {phone_filter}
              AND (:from_ts IS NULL OR c.StartTime >= :from_ts)
              AND (:to_ts_exclusive IS NULL OR c.StartTime < :to_ts_exclusive)
            GROUP BY YEAR(c.StartTime), MONTH(c.StartTime)
            ORDER BY trend_year, trend_month
            """
        )
        rows = (await self._session.execute(sql, params)).mappings().all()
        items: list[MonthlyTrendItem] = []
        prev_total: int | None = None
        for row in rows:
            total = int(row["total_calls"] or 0)
            trend_ratio: Decimal | None = None
            if prev_total is not None and prev_total > 0:
                trend_ratio = (Decimal(total) / Decimal(prev_total)).quantize(Decimal("0.0001"))
            avg_raw = row["avg_duration"]
            avg_duration = Decimal(str(avg_raw)) if avg_raw is not None else Decimal("0")
            items.append(
                MonthlyTrendItem(
                    year=int(row["trend_year"]),
                    month=int(row["trend_month"]),
                    total_calls=total,
                    incoming_calls=int(row["incoming_calls"] or 0),
                    outgoing_calls=int(row["outgoing_calls"] or 0),
                    average_duration_seconds=avg_duration.quantize(Decimal("0.01")),
                    total_duration_seconds=int(row["total_duration_seconds"] or 0),
                    active_days=int(row["active_days"] or 0),
                    trend_ratio=trend_ratio,
                )
            )
            prev_total = total
        return items
