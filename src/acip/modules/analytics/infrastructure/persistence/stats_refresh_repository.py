"""SQL-backed materialized statistics refresh."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


class StatsRefreshRepository:
    """Rebuild materialized analytics tables from CDR/SMS source data."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def refresh_relationships(self, tenant_id: int, from_date: date, to_date: date) -> int:
        """Upsert Relationships from CDR and SMS aggregates."""
        sql = text(
            """
            MERGE INTO Relationships AS target
            USING (
                SELECT
                    :tenant_id AS TenantId,
                    PhoneAId,
                    PhoneBId,
                    SUM(TotalCalls) AS TotalCalls,
                    SUM(IncomingCallsToA) AS IncomingCallsToA,
                    SUM(OutgoingCallsFromA) AS OutgoingCallsFromA,
                    SUM(TotalSms) AS TotalSms,
                    SUM(TotalCallDurationSeconds) AS TotalCallDurationSeconds,
                    MIN(FirstContactAt) AS FirstContactAt,
                    MAX(LastContactAt) AS LastContactAt
                FROM (
                    SELECT
                        CASE WHEN c.CallerPhoneId < c.ReceiverPhoneId THEN c.CallerPhoneId ELSE c.ReceiverPhoneId END AS PhoneAId,
                        CASE WHEN c.CallerPhoneId < c.ReceiverPhoneId THEN c.ReceiverPhoneId ELSE c.CallerPhoneId END AS PhoneBId,
                        COUNT(*) AS TotalCalls,
                        SUM(CASE WHEN c.ReceiverPhoneId = CASE WHEN c.CallerPhoneId < c.ReceiverPhoneId THEN c.CallerPhoneId ELSE c.ReceiverPhoneId END THEN 1 ELSE 0 END) AS IncomingCallsToA,
                        SUM(CASE WHEN c.CallerPhoneId = CASE WHEN c.CallerPhoneId < c.ReceiverPhoneId THEN c.CallerPhoneId ELSE c.ReceiverPhoneId END THEN 1 ELSE 0 END) AS OutgoingCallsFromA,
                        0 AS TotalSms,
                        SUM(c.DurationSeconds) AS TotalCallDurationSeconds,
                        MIN(c.StartTime) AS FirstContactAt,
                        MAX(c.StartTime) AS LastContactAt
                    FROM Cdr c
                    WHERE c.TenantId = :tenant_id
                      AND c.StartTime >= :from_ts
                      AND c.StartTime < :to_ts_exclusive
                    GROUP BY
                        CASE WHEN c.CallerPhoneId < c.ReceiverPhoneId THEN c.CallerPhoneId ELSE c.ReceiverPhoneId END,
                        CASE WHEN c.CallerPhoneId < c.ReceiverPhoneId THEN c.ReceiverPhoneId ELSE c.CallerPhoneId END
                    UNION ALL
                    SELECT
                        CASE WHEN s.SenderPhoneId < s.RecipientPhoneId THEN s.SenderPhoneId ELSE s.RecipientPhoneId END,
                        CASE WHEN s.SenderPhoneId < s.RecipientPhoneId THEN s.RecipientPhoneId ELSE s.SenderPhoneId END,
                        0, 0, 0,
                        COUNT(*) AS TotalSms,
                        0,
                        MIN(s.SentDateTime),
                        MAX(s.SentDateTime)
                    FROM Sms s
                    WHERE s.TenantId = :tenant_id
                      AND s.SentDateTime >= :from_ts
                      AND s.SentDateTime < :to_ts_exclusive
                    GROUP BY
                        CASE WHEN s.SenderPhoneId < s.RecipientPhoneId THEN s.SenderPhoneId ELSE s.RecipientPhoneId END,
                        CASE WHEN s.SenderPhoneId < s.RecipientPhoneId THEN s.RecipientPhoneId ELSE s.SenderPhoneId END
                ) src
                GROUP BY PhoneAId, PhoneBId
            ) AS source
            ON target.TenantId = source.TenantId
               AND target.PhoneAId = source.PhoneAId
               AND target.PhoneBId = source.PhoneBId
            WHEN MATCHED THEN UPDATE SET
                TotalCalls = target.TotalCalls + source.TotalCalls,
                IncomingCallsToA = target.IncomingCallsToA + source.IncomingCallsToA,
                OutgoingCallsFromA = target.OutgoingCallsFromA + source.OutgoingCallsFromA,
                TotalSms = target.TotalSms + source.TotalSms,
                TotalCallDurationSeconds = target.TotalCallDurationSeconds + source.TotalCallDurationSeconds,
                FirstContactAt = CASE
                    WHEN target.FirstContactAt IS NULL THEN source.FirstContactAt
                    WHEN source.FirstContactAt IS NULL THEN target.FirstContactAt
                    WHEN source.FirstContactAt < target.FirstContactAt THEN source.FirstContactAt
                    ELSE target.FirstContactAt END,
                LastContactAt = CASE
                    WHEN target.LastContactAt IS NULL THEN source.LastContactAt
                    WHEN source.LastContactAt IS NULL THEN target.LastContactAt
                    WHEN source.LastContactAt > target.LastContactAt THEN source.LastContactAt
                    ELSE target.LastContactAt END,
                MutualCommunicationRatio = CASE
                    WHEN (target.TotalCalls + source.TotalCalls + target.TotalSms + source.TotalSms) = 0 THEN 0
                    WHEN (target.IncomingCallsToA + source.IncomingCallsToA) > 0
                     AND (target.OutgoingCallsFromA + source.OutgoingCallsFromA) > 0 THEN 1.0
                    ELSE 0.5 END,
                RelationshipStrengthScore = CASE
                    WHEN (target.TotalCalls + source.TotalCalls + target.TotalSms + source.TotalSms) >= 100 THEN 1.0
                    ELSE CAST((target.TotalCalls + source.TotalCalls + target.TotalSms + source.TotalSms) AS DECIMAL(9,6)) / 100.0
                END,
                LastCalculatedAt = SYSUTCDATETIME(),
                UpdatedAtUtc = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT (
                TenantId, PhoneAId, PhoneBId, TotalCalls, IncomingCallsToA, OutgoingCallsFromA,
                TotalSms, TotalCallDurationSeconds, MutualCommunicationRatio, RelationshipStrengthScore,
                FirstContactAt, LastContactAt, LastCalculatedAt, CreatedAtUtc, UpdatedAtUtc
            ) VALUES (
                source.TenantId, source.PhoneAId, source.PhoneBId, source.TotalCalls,
                source.IncomingCallsToA, source.OutgoingCallsFromA, source.TotalSms,
                source.TotalCallDurationSeconds,
                CASE WHEN source.IncomingCallsToA > 0 AND source.OutgoingCallsFromA > 0 THEN 1.0 ELSE 0.5 END,
                CASE WHEN (source.TotalCalls + source.TotalSms) >= 100 THEN 1.0
                     ELSE CAST((source.TotalCalls + source.TotalSms) AS DECIMAL(9,6)) / 100.0 END,
                source.FirstContactAt, source.LastContactAt, SYSUTCDATETIME(), SYSUTCDATETIME(), SYSUTCDATETIME()
            );
            """
        )
        params = self._range_params(tenant_id, from_date, to_date)
        result = self._session.execute(sql, params)
        return int(result.rowcount or 0)

    def refresh_phone_daily(self, tenant_id: int, from_date: date, to_date: date) -> int:
        """Rebuild phone daily statistics for the date window."""
        delete_sql = text(
            """
            DELETE FROM PhoneDailyStatistics
            WHERE TenantId = :tenant_id
              AND StatisticDate >= :from_date
              AND StatisticDate <= :to_date
            """
        )
        self._session.execute(delete_sql, {"tenant_id": tenant_id, "from_date": from_date, "to_date": to_date})

        insert_sql = text(
            """
            INSERT INTO PhoneDailyStatistics (
                TenantId, PhoneId, StatisticDate, TotalCalls, IncomingCalls, OutgoingCalls,
                TotalSms, TotalCallDurationSeconds, AvgCallDurationSeconds, AvgSmsLength,
                UniqueContacts, CalculatedAt
            )
            SELECT
                TenantId,
                PhoneId,
                StatisticDate,
                SUM(TotalCalls) AS TotalCalls,
                SUM(IncomingCalls) AS IncomingCalls,
                SUM(OutgoingCalls) AS OutgoingCalls,
                SUM(TotalSms) AS TotalSms,
                SUM(TotalCallDurationSeconds) AS TotalCallDurationSeconds,
                CASE WHEN SUM(TotalCalls) = 0 THEN 0
                     ELSE CAST(SUM(TotalCallDurationSeconds) AS DECIMAL(10,2)) / SUM(TotalCalls) END,
                CASE WHEN SUM(TotalSms) = 0 THEN 0
                     ELSE CAST(SUM(TotalSmsChars) AS DECIMAL(10,2)) / SUM(TotalSms) END,
                0 AS UniqueContacts,
                SYSUTCDATETIME()
            FROM (
                SELECT c.TenantId, c.CallerPhoneId AS PhoneId, CAST(c.StartTime AS DATE) AS StatisticDate,
                    COUNT(*) AS TotalCalls, 0 AS IncomingCalls, COUNT(*) AS OutgoingCalls,
                    0 AS TotalSms, SUM(c.DurationSeconds) AS TotalCallDurationSeconds, 0 AS TotalSmsChars
                FROM Cdr c
                WHERE c.TenantId = :tenant_id AND c.StartTime >= :from_ts AND c.StartTime < :to_ts_exclusive
                GROUP BY c.TenantId, c.CallerPhoneId, CAST(c.StartTime AS DATE)
                UNION ALL
                SELECT c.TenantId, c.ReceiverPhoneId, CAST(c.StartTime AS DATE),
                    COUNT(*), COUNT(*), 0, 0, SUM(c.DurationSeconds), 0
                FROM Cdr c
                WHERE c.TenantId = :tenant_id AND c.StartTime >= :from_ts AND c.StartTime < :to_ts_exclusive
                GROUP BY c.TenantId, c.ReceiverPhoneId, CAST(c.StartTime AS DATE)
                UNION ALL
                SELECT s.TenantId, s.SenderPhoneId, CAST(s.SentDateTime AS DATE),
                    0, 0, 0, COUNT(*), 0, SUM(s.CharacterCount)
                FROM Sms s
                WHERE s.TenantId = :tenant_id AND s.SentDateTime >= :from_ts AND s.SentDateTime < :to_ts_exclusive
                GROUP BY s.TenantId, s.SenderPhoneId, CAST(s.SentDateTime AS DATE)
                UNION ALL
                SELECT s.TenantId, s.RecipientPhoneId, CAST(s.SentDateTime AS DATE),
                    0, 0, 0, COUNT(*), 0, SUM(s.CharacterCount)
                FROM Sms s
                WHERE s.TenantId = :tenant_id AND s.SentDateTime >= :from_ts AND s.SentDateTime < :to_ts_exclusive
                GROUP BY s.TenantId, s.RecipientPhoneId, CAST(s.SentDateTime AS DATE)
            ) daily
            GROUP BY TenantId, PhoneId, StatisticDate
            """
        )
        result = self._session.execute(insert_sql, self._range_params(tenant_id, from_date, to_date))
        return int(result.rowcount or 0)

    def refresh_phone_monthly(self, tenant_id: int, from_date: date, to_date: date) -> int:
        """Roll up phone daily statistics into monthly aggregates."""
        delete_sql = text(
            """
            DELETE pms FROM PhoneMonthlyStatistics pms
            WHERE pms.TenantId = :tenant_id
              AND DATEFROMPARTS(pms.[Year], pms.[Month], 1) >= DATEFROMPARTS(YEAR(:from_date), MONTH(:from_date), 1)
              AND DATEFROMPARTS(pms.[Year], pms.[Month], 1) <= DATEFROMPARTS(YEAR(:to_date), MONTH(:to_date), 1)
            """
        )
        self._session.execute(
            delete_sql, {"tenant_id": tenant_id, "from_date": from_date, "to_date": to_date}
        )

        insert_sql = text(
            """
            INSERT INTO PhoneMonthlyStatistics (
                TenantId, PhoneId, [Year], [Month], TotalCalls, IncomingCalls, OutgoingCalls,
                TotalSms, TotalCallDurationSeconds, ActiveDays, CommunicationTrendRatio, CalculatedAt
            )
            SELECT
                TenantId,
                PhoneId,
                YEAR(StatisticDate) AS [Year],
                MONTH(StatisticDate) AS [Month],
                SUM(TotalCalls),
                SUM(IncomingCalls),
                SUM(OutgoingCalls),
                SUM(TotalSms),
                SUM(TotalCallDurationSeconds),
                COUNT(DISTINCT StatisticDate) AS ActiveDays,
                NULL AS CommunicationTrendRatio,
                SYSUTCDATETIME()
            FROM PhoneDailyStatistics
            WHERE TenantId = :tenant_id
              AND StatisticDate >= :from_date
              AND StatisticDate <= :to_date
            GROUP BY TenantId, PhoneId, YEAR(StatisticDate), MONTH(StatisticDate)
            """
        )
        result = self._session.execute(
            insert_sql, {"tenant_id": tenant_id, "from_date": from_date, "to_date": to_date}
        )
        return int(result.rowcount or 0)

    def refresh_relationship_statistics(self, tenant_id: int) -> int:
        """Snapshot relationship metrics into RelationshipStatistics."""
        delete_sql = text("DELETE FROM RelationshipStatistics WHERE TenantId = :tenant_id")
        self._session.execute(delete_sql, {"tenant_id": tenant_id})

        insert_sql = text(
            """
            INSERT INTO RelationshipStatistics (
                TenantId, RelationshipId, TotalCalls, TotalSms, MutualCommunicationRatio,
                RelationshipStrengthScore, FirstContactAt, LastContactAt, CalculatedAt
            )
            SELECT
                TenantId, RelationshipId, TotalCalls, TotalSms, MutualCommunicationRatio,
                RelationshipStrengthScore, FirstContactAt, LastContactAt, SYSUTCDATETIME()
            FROM Relationships
            WHERE TenantId = :tenant_id
            """
        )
        result = self._session.execute(insert_sql, {"tenant_id": tenant_id})
        return int(result.rowcount or 0)

    def refresh_communication_statistics(self, tenant_id: int, from_date: date, to_date: date) -> int:
        """Rebuild tenant daily communication aggregates."""
        delete_sql = text(
            """
            DELETE FROM CommunicationStatistics
            WHERE TenantId = :tenant_id
              AND PeriodType = 'DAY'
              AND PeriodStart >= :from_date
              AND PeriodEnd <= :to_date
            """
        )
        self._session.execute(
            delete_sql, {"tenant_id": tenant_id, "from_date": from_date, "to_date": to_date}
        )

        insert_sql = text(
            """
            INSERT INTO CommunicationStatistics (
                TenantId, PeriodType, PeriodStart, PeriodEnd, TotalCalls, TotalSms,
                UniquePhones, UniqueRelationships, AvgCallDurationSeconds, CalculatedAt
            )
            SELECT
                :tenant_id,
                'DAY',
                d.PeriodStart,
                d.PeriodStart,
                ISNULL(c.TotalCalls, 0),
                ISNULL(s.TotalSms, 0),
                ISNULL(p.UniquePhones, 0),
                ISNULL(r.UniqueRelationships, 0),
                ISNULL(c.AvgDuration, 0),
                SYSUTCDATETIME()
            FROM (
                SELECT DISTINCT CAST(StartTime AS DATE) AS PeriodStart
                FROM Cdr WHERE TenantId = :tenant_id
                  AND StartTime >= :from_ts AND StartTime < :to_ts_exclusive
                UNION
                SELECT DISTINCT CAST(SentDateTime AS DATE)
                FROM Sms WHERE TenantId = :tenant_id
                  AND SentDateTime >= :from_ts AND SentDateTime < :to_ts_exclusive
            ) d
            LEFT JOIN (
                SELECT CAST(StartTime AS DATE) AS PeriodStart,
                    COUNT(*) AS TotalCalls,
                    AVG(CAST(DurationSeconds AS DECIMAL(10,2))) AS AvgDuration
                FROM Cdr
                WHERE TenantId = :tenant_id AND StartTime >= :from_ts AND StartTime < :to_ts_exclusive
                GROUP BY CAST(StartTime AS DATE)
            ) c ON c.PeriodStart = d.PeriodStart
            LEFT JOIN (
                SELECT CAST(SentDateTime AS DATE) AS PeriodStart, COUNT(*) AS TotalSms
                FROM Sms
                WHERE TenantId = :tenant_id AND SentDateTime >= :from_ts AND SentDateTime < :to_ts_exclusive
                GROUP BY CAST(SentDateTime AS DATE)
            ) s ON s.PeriodStart = d.PeriodStart
            LEFT JOIN (
                SELECT StatisticDate AS PeriodStart, COUNT(DISTINCT PhoneId) AS UniquePhones
                FROM PhoneDailyStatistics
                WHERE TenantId = :tenant_id AND StatisticDate >= :from_date AND StatisticDate <= :to_date
                GROUP BY StatisticDate
            ) p ON p.PeriodStart = d.PeriodStart
            LEFT JOIN (
                SELECT CAST(LastContactAt AS DATE) AS PeriodStart, COUNT(*) AS UniqueRelationships
                FROM Relationships
                WHERE TenantId = :tenant_id
                GROUP BY CAST(LastContactAt AS DATE)
            ) r ON r.PeriodStart = d.PeriodStart
            """
        )
        result = self._session.execute(insert_sql, self._range_params(tenant_id, from_date, to_date))
        return int(result.rowcount or 0)

    def refresh_risk_statistics(self, tenant_id: int, from_date: date, to_date: date) -> int:
        """Generate basic risk statistics from high-activity phones."""
        delete_sql = text(
            """
            DELETE FROM RiskStatistics
            WHERE TenantId = :tenant_id
              AND PeriodStart >= :from_date
              AND PeriodEnd <= :to_date
            """
        )
        self._session.execute(
            delete_sql, {"tenant_id": tenant_id, "from_date": from_date, "to_date": to_date}
        )

        insert_sql = text(
            """
            INSERT INTO RiskStatistics (
                TenantId, PhoneId, RelationshipId, RiskScore, AnomalyCount,
                HighRiskIndicatorCount, PeriodStart, PeriodEnd, CalculatedAt
            )
            SELECT
                pds.TenantId,
                pds.PhoneId,
                NULL,
                CASE
                    WHEN SUM(pds.TotalCalls + pds.TotalSms) >= 200 THEN CAST(0.9 AS DECIMAL(9,6))
                    WHEN SUM(pds.TotalCalls + pds.TotalSms) >= 100 THEN CAST(0.7 AS DECIMAL(9,6))
                    WHEN SUM(pds.TotalCalls + pds.TotalSms) >= 50 THEN CAST(0.5 AS DECIMAL(9,6))
                    ELSE CAST(0.2 AS DECIMAL(9,6))
                END,
                CASE WHEN SUM(pds.TotalCalls + pds.TotalSms) >= 100 THEN 1 ELSE 0 END,
                CASE WHEN SUM(pds.TotalCalls + pds.TotalSms) >= 200 THEN 1 ELSE 0 END,
                :from_date,
                :to_date,
                SYSUTCDATETIME()
            FROM PhoneDailyStatistics pds
            WHERE pds.TenantId = :tenant_id
              AND pds.StatisticDate >= :from_date
              AND pds.StatisticDate <= :to_date
            GROUP BY pds.TenantId, pds.PhoneId
            HAVING SUM(pds.TotalCalls + pds.TotalSms) >= 50
            """
        )
        result = self._session.execute(
            insert_sql,
            {"tenant_id": tenant_id, "from_date": from_date, "to_date": to_date},
        )
        return int(result.rowcount or 0)

    def purge_tenant_stats(self, tenant_id: int) -> None:
        """Delete all materialized stats for a tenant (full refresh)."""
        for table in (
            "RiskStatistics",
            "CommunicationStatistics",
            "RelationshipStatistics",
            "PhoneMonthlyStatistics",
            "PhoneDailyStatistics",
            "Relationships",
        ):
            self._session.execute(text(f"DELETE FROM {table} WHERE TenantId = :tenant_id"), {"tenant_id": tenant_id})

    @staticmethod
    def _range_params(tenant_id: int, from_date: date, to_date: date) -> dict[str, Any]:
        to_exclusive = to_date + timedelta(days=1)
        return {
            "tenant_id": tenant_id,
            "from_date": from_date,
            "to_date": to_date,
            "from_ts": datetime.combine(from_date, datetime.min.time()),
            "to_ts_exclusive": datetime.combine(to_exclusive, datetime.min.time()),
        }
