"""SQL Server knowledge retrieval for copilot RAG."""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from acip.modules.copilot.application.dtos.copilot_dtos import (
    ClassifiedQuestion,
    CopilotAskRequest,
    CopilotIntent,
    EvidenceRecord,
    EvidenceSourceType,
)
from acip.modules.copilot.application.ports.copilot_ports import ISqlKnowledgeRetriever


class SqlCopilotRetriever(ISqlKnowledgeRetriever):
    """Retrieve cited records from SQL Server."""

    def __init__(self, session: AsyncSession, max_rows: int = 25) -> None:
        self._session = session
        self._max_rows = max_rows

    async def _safe_mappings(self, stmt, params: dict) -> list:
        """Run a query; return [] when tables/columns are missing in partial dev schemas."""
        try:
            result = await self._session.execute(stmt, params)
            return result.mappings().all()
        except ProgrammingError:
            await self._session.rollback()
            return []

    async def retrieve(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        phone_id = classified.phone_id or await self._resolve_phone_id(request)
        classified_with_phone = ClassifiedQuestion(
            intent=classified.intent,
            confidence=classified.confidence,
            phone_id=phone_id,
            phone_id_b=classified.phone_id_b,
            search_terms=classified.search_terms,
        )

        handlers = {
            CopilotIntent.TOP_CONTACTS: self._top_contacts,
            CopilotIntent.MONTHLY_SUMMARY: self._monthly_summary,
            CopilotIntent.FIND_FINANCE_SMS: self._finance_sms,
            CopilotIntent.COMMUNICATION_SPIKES: self._spikes,
            CopilotIntent.COMPARE_PHONES: self._compare_phones,
            CopilotIntent.GENERAL: self._general,
        }
        return await handlers[classified.intent](request, classified_with_phone)

    def _phone_number_candidates(self, number: str) -> list[str]:
        cleaned = number.strip()
        candidates = {cleaned, cleaned.lstrip("+")}
        if not cleaned.startswith("+"):
            candidates.add(f"+{cleaned}")
        return list(candidates)

    async def _resolve_phone_id(self, request: CopilotAskRequest) -> int | None:
        match = re.search(r"\+?\d{10,15}", request.question)
        if not match:
            return None
        number = match.group(0)
        for candidate in self._phone_number_candidates(number):
            row = (
                await self._session.execute(
                    text(
                        """
                        SELECT PhoneId FROM Phones
                        WHERE TenantId = :tenant_id
                          AND (
                            InternationalFormat = :number
                            OR E164 = :number
                            OR NormalizedNumber = :number
                            OR OriginalNumber = :number
                          )
                        """
                    ),
                    {"tenant_id": request.tenant_id, "number": candidate},
                )
            ).first()
            if row:
                return int(row[0])
        return None

    def _from_date(self, lookback_days: int) -> date:
        return (datetime.now(timezone.utc) - timedelta(days=lookback_days)).date()

    async def _top_contacts(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        if classified.phone_id is None:
            return []

        rows = await self._safe_mappings(
            text(
                f"""
                SELECT TOP ({self._max_rows})
                    r.RelationshipId,
                    CASE WHEN r.PhoneAId = :phone_id THEN r.PhoneBId ELSE r.PhoneAId END AS counterparty_id,
                    CASE WHEN r.PhoneAId = :phone_id THEN pb.InternationalFormat ELSE pa.InternationalFormat END AS counterparty_number,
                    r.TotalCalls,
                    r.TotalSms,
                    r.RelationshipStrengthScore,
                    r.LastContactAtUtc
                FROM Relationships r
                INNER JOIN Phones pa ON pa.PhoneId = r.PhoneAId
                INNER JOIN Phones pb ON pb.PhoneId = r.PhoneBId
                WHERE r.TenantId = :tenant_id
                  AND (r.PhoneAId = :phone_id OR r.PhoneBId = :phone_id)
                ORDER BY (r.TotalCalls + r.TotalSms) DESC, r.RelationshipStrengthScore DESC
                """
            ),
            {"tenant_id": request.tenant_id, "phone_id": classified.phone_id},
        )

        if not rows:
            return await self._top_contacts_from_cdr_sms(request, classified)

        evidence: list[EvidenceRecord] = []
        for row in rows:
            excerpt = (
                f"Counterparty {row['counterparty_number']} (phone ID {row['counterparty_id']}): "
                f"{row['TotalCalls']} calls, {row['TotalSms']} SMS, "
                f"strength {row['RelationshipStrengthScore']}, last contact {row['LastContactAtUtc']}"
            )
            evidence.append(
                EvidenceRecord(
                    source_type=EvidenceSourceType.SQL,
                    source_name="Relationships",
                    record_id=str(row["RelationshipId"]),
                    excerpt=excerpt,
                    metadata={
                        "counterparty_id": int(row["counterparty_id"]),
                        "total_calls": int(row["TotalCalls"] or 0),
                        "total_sms": int(row["TotalSms"] or 0),
                    },
                )
            )
        return evidence

    async def _top_contacts_from_cdr_sms(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        """Fallback when Relationships rows are not materialized yet."""
        counters: dict[int, dict] = {}

        call_rows = await self._safe_mappings(
            text(
                """
                SELECT
                    CASE WHEN c.CallerPhoneId = :phone_id THEN c.ReceiverPhoneId ELSE c.CallerPhoneId END AS counterparty_id,
                    CASE WHEN c.CallerPhoneId = :phone_id THEN c.ReceiverNumber ELSE c.CallerNumber END AS counterparty_number,
                    COUNT(*) AS call_count
                FROM Cdr c
                WHERE c.TenantId = :tenant_id
                  AND (c.CallerPhoneId = :phone_id OR c.ReceiverPhoneId = :phone_id)
                GROUP BY
                    CASE WHEN c.CallerPhoneId = :phone_id THEN c.ReceiverPhoneId ELSE c.CallerPhoneId END,
                    CASE WHEN c.CallerPhoneId = :phone_id THEN c.ReceiverNumber ELSE c.CallerNumber END
                """
            ),
            {"tenant_id": request.tenant_id, "phone_id": classified.phone_id},
        )
        for row in call_rows:
            pid = int(row["counterparty_id"])
            entry = counters.setdefault(
                pid,
                {
                    "counterparty_number": row["counterparty_number"],
                    "call_count": 0,
                    "sms_count": 0,
                },
            )
            entry["call_count"] += int(row["call_count"] or 0)

        sms_rows = await self._safe_mappings(
            text(
                """
                SELECT
                    CASE WHEN s.SenderPhoneId = :phone_id THEN s.RecipientPhoneId ELSE s.SenderPhoneId END AS counterparty_id,
                    CASE WHEN s.SenderPhoneId = :phone_id THEN s.RecipientNumber ELSE s.SenderNumber END AS counterparty_number,
                    COUNT(*) AS sms_count
                FROM Sms s
                WHERE s.TenantId = :tenant_id
                  AND (s.SenderPhoneId = :phone_id OR s.RecipientPhoneId = :phone_id)
                GROUP BY
                    CASE WHEN s.SenderPhoneId = :phone_id THEN s.RecipientPhoneId ELSE s.SenderPhoneId END,
                    CASE WHEN s.SenderPhoneId = :phone_id THEN s.RecipientNumber ELSE s.SenderNumber END
                """
            ),
            {"tenant_id": request.tenant_id, "phone_id": classified.phone_id},
        )
        for row in sms_rows:
            pid = int(row["counterparty_id"])
            entry = counters.setdefault(
                pid,
                {
                    "counterparty_number": row["counterparty_number"],
                    "call_count": 0,
                    "sms_count": 0,
                },
            )
            entry["sms_count"] += int(row["sms_count"] or 0)

        ranked = sorted(
            counters.items(),
            key=lambda item: item[1]["call_count"] + item[1]["sms_count"],
            reverse=True,
        )[: self._max_rows]

        return [
            EvidenceRecord(
                source_type=EvidenceSourceType.SQL,
                source_name="Cdr+Sms",
                record_id=f"contact-{pid}",
                excerpt=(
                    f"Counterparty {data['counterparty_number']} (phone ID {pid}): "
                    f"{data['call_count']} calls, {data['sms_count']} SMS"
                ),
                metadata={
                    "counterparty_id": pid,
                    "total_calls": data["call_count"],
                    "total_sms": data["sms_count"],
                },
            )
            for pid, data in ranked
        ]

    async def _monthly_summary(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        from_date = self._from_date(request.lookback_days)
        evidence: list[EvidenceRecord] = []

        if classified.phone_id is not None:
            daily_rows = await self._safe_mappings(
                text(
                    f"""
                    SELECT TOP ({self._max_rows})
                        StatisticId, StatisticDate, TotalCalls, TotalSms,
                        TotalCallDurationSeconds, UniqueContacts
                    FROM PhoneDailyStatistics
                    WHERE TenantId = :tenant_id AND PhoneId = :phone_id
                      AND StatisticDate >= :from_date
                    ORDER BY StatisticDate DESC
                    """
                ),
                {
                    "tenant_id": request.tenant_id,
                    "phone_id": classified.phone_id,
                    "from_date": from_date,
                },
            )
            for row in daily_rows:
                evidence.append(
                    EvidenceRecord(
                        source_type=EvidenceSourceType.SQL,
                        source_name="PhoneDailyStatistics",
                        record_id=str(row["StatisticId"]),
                        excerpt=(
                            f"Date {row['StatisticDate']}: {row['TotalCalls']} calls, "
                            f"{row['TotalSms']} SMS, {row['UniqueContacts']} unique contacts"
                        ),
                        metadata={"statistic_date": str(row["StatisticDate"])},
                    )
                )

        from_ts = datetime.combine(from_date, time.min, tzinfo=timezone.utc)
        summary_rows = await self._safe_mappings(
            text(
                """
                SELECT
                    COUNT(*) AS sms_count,
                    COUNT(DISTINCT SenderPhoneId) AS unique_senders
                FROM Sms
                WHERE TenantId = :tenant_id
                  AND SentDateTime >= :from_ts
                  AND (:phone_id IS NULL OR SenderPhoneId = :phone_id OR RecipientPhoneId = :phone_id)
                """
            ),
            {
                "tenant_id": request.tenant_id,
                "from_ts": from_ts,
                "phone_id": classified.phone_id,
            },
        )
        cdr_rows = await self._safe_mappings(
            text(
                """
                SELECT COUNT(*) AS call_count
                FROM Cdr
                WHERE TenantId = :tenant_id
                  AND StartTime >= :from_ts
                  AND (:phone_id IS NULL OR CallerPhoneId = :phone_id OR ReceiverPhoneId = :phone_id)
                """
            ),
            {
                "tenant_id": request.tenant_id,
                "from_ts": from_ts,
                "phone_id": classified.phone_id,
            },
        )

        if summary_rows:
            summary_row = summary_rows[0]
            evidence.append(
                EvidenceRecord(
                    source_type=EvidenceSourceType.SQL,
                    source_name="Sms",
                    record_id=f"aggregate-sms-{from_date}",
                    excerpt=(
                        f"Last {request.lookback_days} days: {summary_row['sms_count']} SMS, "
                        f"{summary_row['unique_senders']} unique senders"
                    ),
                    metadata={"sms_count": int(summary_row["sms_count"] or 0)},
                )
            )
        if cdr_rows:
            cdr_row = cdr_rows[0]
            evidence.append(
                EvidenceRecord(
                    source_type=EvidenceSourceType.SQL,
                    source_name="Cdr",
                    record_id=f"aggregate-cdr-{from_date}",
                    excerpt=f"Last {request.lookback_days} days: {cdr_row['call_count']} CDR records",
                    metadata={"call_count": int(cdr_row["call_count"] or 0)},
                )
            )
        return evidence

    async def _finance_sms(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        from_ts = datetime.combine(
            self._from_date(request.lookback_days), time.min, tzinfo=timezone.utc
        )
        rows = await self._safe_mappings(
            text(
                f"""
                SELECT TOP ({self._max_rows})
                    s.SmsId, s.SentDateTime, s.SenderNumber, s.RecipientNumber,
                    LEFT(s.MessageBody, 180) AS snippet, t.TopicSlug, t.TopicName
                FROM Sms s
                INNER JOIN SmsTopics st ON st.SmsId = s.SmsId
                INNER JOIN Topics t ON t.TopicId = st.TopicId
                WHERE s.TenantId = :tenant_id
                  AND s.SentDateTime >= :from_ts
                  AND (
                    t.TopicSlug LIKE '%finance%'
                    OR t.TopicSlug LIKE '%financial%'
                    OR t.TopicSlug LIKE '%payment%'
                    OR t.TopicName LIKE '%finance%'
                    OR t.TopicName LIKE '%payment%'
                  )
                  AND (:phone_id IS NULL OR s.SenderPhoneId = :phone_id OR s.RecipientPhoneId = :phone_id)
                ORDER BY s.SentDateTime DESC
                """
            ),
            {
                "tenant_id": request.tenant_id,
                "from_ts": from_ts,
                "phone_id": classified.phone_id,
            },
        )

        if not rows:
            rows = await self._safe_mappings(
                text(
                    f"""
                    SELECT TOP ({self._max_rows})
                        s.SmsId, s.SentDateTime, s.SenderNumber, s.RecipientNumber,
                        LEFT(s.MessageBody, 180) AS snippet
                    FROM Sms s
                    WHERE s.TenantId = :tenant_id
                      AND s.SentDateTime >= :from_ts
                      AND (
                        s.MessageBody LIKE N'%دينار%'
                        OR s.MessageBody LIKE N'%تحويل%'
                        OR s.MessageBody LIKE N'%فاتورة%'
                        OR s.MessageBody LIKE N'%payment%'
                        OR s.MessageBody LIKE N'%bank%'
                        OR s.MessageBody LIKE N'%finance%'
                        OR s.MessageBody LIKE N'%money%'
                      )
                      AND (:phone_id IS NULL OR s.SenderPhoneId = :phone_id OR s.RecipientPhoneId = :phone_id)
                    ORDER BY s.SentDateTime DESC
                    """
                ),
                {
                    "tenant_id": request.tenant_id,
                    "from_ts": from_ts,
                    "phone_id": classified.phone_id,
                },
            )

        return [
            EvidenceRecord(
                source_type=EvidenceSourceType.SQL,
                source_name="Sms",
                record_id=str(row["SmsId"]),
                excerpt=(
                    f"SMS {row['SmsId']} ({row['SentDateTime']}): "
                    f"{row['SenderNumber']} → {row['RecipientNumber']}: {row['snippet']}"
                ),
                metadata={"sent_at": str(row["SentDateTime"])},
            )
            for row in rows
        ]

    async def _spikes(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        from_date = self._from_date(request.lookback_days)
        params: dict = {"tenant_id": request.tenant_id, "from_date": from_date, "phone_id": classified.phone_id}

        rows = await self._safe_mappings(
            text(
                f"""
                SELECT TOP ({self._max_rows})
                    activity_date AS StatisticDate,
                    SUM(call_count) AS TotalCalls,
                    SUM(sms_count) AS TotalSms,
                    SUM(call_count + sms_count) AS total_activity
                FROM (
                    SELECT CAST(c.StartTime AS DATE) AS activity_date, COUNT(*) AS call_count, 0 AS sms_count
                    FROM Cdr c
                    WHERE c.TenantId = :tenant_id
                      AND CAST(c.StartTime AS DATE) >= :from_date
                      AND (:phone_id IS NULL OR c.CallerPhoneId = :phone_id OR c.ReceiverPhoneId = :phone_id)
                    GROUP BY CAST(c.StartTime AS DATE)

                    UNION ALL

                    SELECT CAST(s.SentDateTime AS DATE), 0, COUNT(*)
                    FROM Sms s
                    WHERE s.TenantId = :tenant_id
                      AND CAST(s.SentDateTime AS DATE) >= :from_date
                      AND (:phone_id IS NULL OR s.SenderPhoneId = :phone_id OR s.RecipientPhoneId = :phone_id)
                    GROUP BY CAST(s.SentDateTime AS DATE)
                ) daily
                GROUP BY activity_date
                HAVING SUM(call_count + sms_count) > 1
                ORDER BY total_activity DESC
                """
            ),
            params,
        )

        return [
            EvidenceRecord(
                source_type=EvidenceSourceType.SQL,
                source_name="Cdr+Sms",
                record_id=f"spike-{row['StatisticDate']}",
                excerpt=(
                    f"High activity on {row['StatisticDate']}: "
                    f"{row['TotalCalls']} calls + {row['TotalSms']} SMS = {row['total_activity']}"
                ),
                metadata={"total_activity": int(row["total_activity"])},
            )
            for row in rows
        ]

    async def _compare_phones(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        if classified.phone_id is None or classified.phone_id_b is None:
            return []

        evidence: list[EvidenceRecord] = []
        rel_rows = await self._safe_mappings(
            text(
                """
                SELECT
                    RelationshipId, TotalCalls, TotalSms, TotalCallDurationSeconds,
                    MutualCommunicationRatio, RelationshipStrengthScore, LastContactAtUtc
                FROM Relationships
                WHERE TenantId = :tenant_id
                  AND (
                    (PhoneAId = :phone_a AND PhoneBId = :phone_b)
                    OR (PhoneAId = :phone_b AND PhoneBId = :phone_a)
                  )
                """
            ),
            {
                "tenant_id": request.tenant_id,
                "phone_a": classified.phone_id,
                "phone_b": classified.phone_id_b,
            },
        )

        if rel_rows:
            rel_row = rel_rows[0]
            evidence.append(
                EvidenceRecord(
                    source_type=EvidenceSourceType.SQL,
                    source_name="Relationships",
                    record_id=str(rel_row["RelationshipId"]),
                    excerpt=(
                        f"Direct relationship: {rel_row['TotalCalls']} calls, {rel_row['TotalSms']} SMS, "
                        f"duration {rel_row['TotalCallDurationSeconds']}s, "
                        f"mutuality {rel_row['MutualCommunicationRatio']}, "
                        f"strength {rel_row['RelationshipStrengthScore']}"
                    ),
                    metadata={"relationship_id": int(rel_row["RelationshipId"])},
                )
            )

        for pid in (classified.phone_id, classified.phone_id_b):
            phone_rows = await self._safe_mappings(
                text(
                    """
                    SELECT PhoneId, InternationalFormat, Label
                    FROM Phones WHERE TenantId = :tenant_id AND PhoneId = :phone_id
                    """
                ),
                {"tenant_id": request.tenant_id, "phone_id": pid},
            )
            if phone_rows:
                phone_row = phone_rows[0]
                label_suffix = f" ({phone_row['Label']})" if phone_row["Label"] else ""
                evidence.append(
                    EvidenceRecord(
                        source_type=EvidenceSourceType.SQL,
                        source_name="Phones",
                        record_id=str(phone_row["PhoneId"]),
                        excerpt=(
                            f"Phone {phone_row['PhoneId']}: {phone_row['InternationalFormat']}{label_suffix}"
                        ),
                        metadata={"phone_id": int(phone_row["PhoneId"])},
                    )
                )
        return evidence

    async def _general(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        if classified.phone_id is not None:
            return await self._top_contacts(request, classified)
        return await self._monthly_summary(request, classified)
