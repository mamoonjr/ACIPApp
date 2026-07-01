"""Fetch SMS samples and assemble behavioral insights for a phone."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from acip.modules.copilot.application.dtos.copilot_dtos import (
    CopilotAskRequest,
    EvidenceRecord,
    EvidenceSourceType,
)
from acip.modules.copilot.domain.services.behavioral_pattern_analyzer import (
    BEHAVIORAL_DISCLAIMER,
    BehavioralPattern,
    BehavioralPatternAnalyzer,
)


class BehavioralInsightsService:
    """SQL-backed behavioral pattern extraction for copilot."""

    def __init__(self, session: AsyncSession, lookback_days: int = 30) -> None:
        self._session = session
        self._lookback_days = lookback_days
        self._analyzer = BehavioralPatternAnalyzer()

    async def build_patterns(
        self,
        request: CopilotAskRequest,
        evidence: list[EvidenceRecord],
    ) -> list[BehavioralPattern]:
        phone_id = request.phone_id
        if phone_id is None:
            return self._analyzer.analyze(None, evidence)

        sms_bodies = await self._fetch_recent_sms_bodies(request.tenant_id, phone_id)
        temporal_evidence = await self._fetch_hourly_activity(request.tenant_id, phone_id)
        merged_evidence = evidence + temporal_evidence
        return self._analyzer.analyze(phone_id, merged_evidence, sms_bodies=sms_bodies)

    async def _fetch_recent_sms_bodies(self, tenant_id: int, phone_id: int) -> list[str]:
        rows = (
            await self._session.execute(
                text(
                    """
                    SELECT TOP (40) s.MessageBody
                    FROM Sms s
                    INNER JOIN Phones p ON p.NormalizedNumber = s.SenderNumber OR p.NormalizedNumber = s.RecipientNumber
                    WHERE s.TenantId = :tenant_id
                      AND p.PhoneId = :phone_id
                      AND s.MessageBody IS NOT NULL
                      AND s.SentDateTime >= DATEADD(day, -:lookback, SYSUTCDATETIME())
                    ORDER BY s.SentDateTime DESC
                    """
                ),
                {
                    "tenant_id": tenant_id,
                    "phone_id": phone_id,
                    "lookback": self._lookback_days,
                },
            )
        ).all()
        return [str(row[0]) for row in rows if row[0]]

    async def _fetch_hourly_activity(
        self, tenant_id: int, phone_id: int
    ) -> list[EvidenceRecord]:
        rows = (
            await self._session.execute(
                text(
                    """
                    SELECT TOP (24)
                        DATEPART(hour, s.SentDateTime) AS hour_utc,
                        COUNT(*) AS cnt
                    FROM Sms s
                    INNER JOIN Phones p ON p.NormalizedNumber = s.SenderNumber OR p.NormalizedNumber = s.RecipientNumber
                    WHERE s.TenantId = :tenant_id
                      AND p.PhoneId = :phone_id
                      AND s.SentDateTime >= DATEADD(day, -:lookback, SYSUTCDATETIME())
                    GROUP BY DATEPART(hour, s.SentDateTime)
                    ORDER BY cnt DESC
                    """
                ),
                {
                    "tenant_id": tenant_id,
                    "phone_id": phone_id,
                    "lookback": self._lookback_days,
                },
            )
        ).mappings().all()

        evidence: list[EvidenceRecord] = []
        for row in rows:
            hour = int(row["hour_utc"])
            evidence.append(
                EvidenceRecord(
                    source_type=EvidenceSourceType.SQL,
                    source_name="SmsActivity",
                    record_id=f"hour-{hour}",
                    excerpt=f"Hour {hour:02d}:00 — {row['cnt']} SMS",
                    metadata={"hour_utc": hour, "count": int(row["cnt"])},
                )
            )
        return evidence

    @property
    def disclaimer(self) -> str:
        return BEHAVIORAL_DISCLAIMER
