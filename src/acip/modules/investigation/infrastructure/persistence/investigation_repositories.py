"""Investigation async repositories."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from acip.modules.investigation.application.dtos.investigation_dtos import (
    CounterpartyCallRecord,
    CounterpartyProfile,
    CounterpartySmsRecord,
    RelationshipItem,
    RiskIndicatorItem,
    RiskStatisticsItem,
    TimelineEvent,
)
from acip.shared_kernel.application.pagination import PageRequest, PageResult
from acip.shared_kernel.infrastructure.database.models.ai import RiskIndicatorModel
from acip.shared_kernel.infrastructure.database.models.cdr import CdrModel
from acip.shared_kernel.infrastructure.database.models.phone import PhoneModel
from acip.shared_kernel.infrastructure.database.models.relationship import RelationshipModel, RiskStatisticsModel
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel


class AsyncTimelineRepository:
    """Build unified timelines from CDR and SMS."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_timeline(
        self,
        tenant_id: int,
        phone_id: int,
        *,
        start_from: datetime | None,
        start_to: datetime | None,
        page: PageRequest,
    ) -> PageResult[TimelineEvent]:
        cdr_stmt = select(CdrModel).where(
            CdrModel.tenant_id == tenant_id,
            or_(CdrModel.caller_phone_id == phone_id, CdrModel.receiver_phone_id == phone_id),
        )
        sms_stmt = select(SmsModel).where(
            SmsModel.tenant_id == tenant_id,
            or_(SmsModel.sender_phone_id == phone_id, SmsModel.recipient_phone_id == phone_id),
        )
        if start_from:
            cdr_stmt = cdr_stmt.where(CdrModel.start_time >= start_from)
            sms_stmt = sms_stmt.where(SmsModel.sent_date_time >= start_from)
        if start_to:
            cdr_stmt = cdr_stmt.where(CdrModel.start_time <= start_to)
            sms_stmt = sms_stmt.where(SmsModel.sent_date_time <= start_to)

        cdr_rows = (await self._session.scalars(cdr_stmt)).all()
        sms_rows = (await self._session.scalars(sms_stmt)).all()

        events: list[TimelineEvent] = []
        for row in cdr_rows:
            is_outbound = row.caller_phone_id == phone_id
            events.append(
                TimelineEvent(
                    event_id=f"cdr-{row.cdr_id}",
                    event_type="CDR",
                    direction=row.call_direction,
                    counterparty_number=row.receiver_number if is_outbound else row.caller_number,
                    caller_number=row.caller_number,
                    receiver_number=row.receiver_number,
                    event_time=row.start_time,
                    summary=f"Call {row.duration_seconds}s",
                    source_id=row.cdr_id,
                    duration_seconds=row.duration_seconds,
                    message_body=None,
                )
            )
        for row in sms_rows:
            is_outbound = row.sender_phone_id == phone_id
            body = (row.message_body or "").strip()
            if body:
                summary = body if len(body) <= 120 else f"{body[:117]}..."
            else:
                summary = f"SMS ({row.character_count} chars)"
            events.append(
                TimelineEvent(
                    event_id=f"sms-{row.sms_id}",
                    event_type="SMS",
                    direction=row.message_direction,
                    counterparty_number=row.recipient_number if is_outbound else row.sender_number,
                    caller_number=row.sender_number,
                    receiver_number=row.recipient_number,
                    event_time=row.sent_date_time,
                    summary=summary,
                    source_id=row.sms_id,
                    duration_seconds=None,
                    message_body=body or None,
                )
            )

        events.sort(key=lambda event: event.event_time, reverse=True)
        total = len(events)
        page_items = events[page.offset : page.offset + page.page_size]
        return PageResult(items=page_items, page=page.page, page_size=page.page_size, total=total)


class AsyncRelationshipRepository:
    """Relationship graph queries."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for_phone(
        self,
        tenant_id: int,
        phone_id: int,
        page: PageRequest,
    ) -> PageResult[RelationshipItem]:
        try:
            base = select(RelationshipModel).where(
                RelationshipModel.tenant_id == tenant_id,
                or_(
                    RelationshipModel.phone_a_id == phone_id,
                    RelationshipModel.phone_b_id == phone_id,
                ),
            )
            total = await self._session.scalar(select(func.count()).select_from(base.subquery()))
            stmt = (
                base.order_by(RelationshipModel.relationship_strength_score.desc())
                .offset(page.offset)
                .limit(page.page_size)
            )
            rows = (await self._session.scalars(stmt)).all()
        except ProgrammingError:
            await self._session.rollback()
            return await self._list_for_phone_from_activity(tenant_id, phone_id, page)

        if not rows:
            return await self._list_for_phone_from_activity(tenant_id, phone_id, page)

        items = [
            self._to_relationship_item(row, phone_id)
            for row in rows
        ]
        items = await self._enrich_peer_details(tenant_id, phone_id, items)
        return PageResult(items=items, page=page.page, page_size=page.page_size, total=int(total or 0))

    def _to_relationship_item(self, row: RelationshipModel, phone_id: int) -> RelationshipItem:
        peer_id = row.phone_b_id if row.phone_a_id == phone_id else row.phone_a_id
        return RelationshipItem(
            relationship_id=row.relationship_id,
            phone_a_id=row.phone_a_id,
            phone_b_id=row.phone_b_id,
            peer_phone_id=peer_id,
            peer_number="",
            peer_label=None,
            total_calls=row.total_calls,
            total_sms=row.total_sms,
            total_call_duration_seconds=int(row.total_call_duration_seconds or 0),
            relationship_strength_score=row.relationship_strength_score,
            first_contact_at=row.first_contact_at,
            last_contact_at=row.last_contact_at,
        )

    async def _enrich_peer_details(
        self,
        tenant_id: int,
        phone_id: int,
        items: list[RelationshipItem],
    ) -> list[RelationshipItem]:
        if not items:
            return items
        peer_ids = {item.peer_phone_id for item in items}
        phones = (
            await self._session.scalars(
                select(PhoneModel).where(
                    PhoneModel.tenant_id == tenant_id,
                    PhoneModel.phone_id.in_(peer_ids),
                )
            )
        ).all()
        phone_by_id = {phone.phone_id: phone for phone in phones}
        enriched: list[RelationshipItem] = []
        for item in items:
            phone = phone_by_id.get(item.peer_phone_id)
            enriched.append(
                RelationshipItem(
                    relationship_id=item.relationship_id,
                    phone_a_id=item.phone_a_id,
                    phone_b_id=item.phone_b_id,
                    peer_phone_id=item.peer_phone_id,
                    peer_number=phone.international_format if phone else item.peer_number or str(item.peer_phone_id),
                    peer_label=phone.label if phone else item.peer_label,
                    total_calls=item.total_calls,
                    total_sms=item.total_sms,
                    total_call_duration_seconds=item.total_call_duration_seconds,
                    relationship_strength_score=item.relationship_strength_score,
                    first_contact_at=item.first_contact_at,
                    last_contact_at=item.last_contact_at,
                )
            )
        return await self._enrich_call_durations(tenant_id, phone_id, enriched)

    async def _enrich_call_durations(
        self,
        tenant_id: int,
        phone_id: int,
        items: list[RelationshipItem],
    ) -> list[RelationshipItem]:
        if not items:
            return items
        from sqlalchemy import text

        rows = (
            await self._session.execute(
                text(
                    """
                    SELECT peer_id, SUM(duration_seconds) AS total_duration
                    FROM (
                        SELECT
                            CASE
                                WHEN c.CallerPhoneId = :phone_id THEN c.ReceiverPhoneId
                                ELSE c.CallerPhoneId
                            END AS peer_id,
                            c.DurationSeconds AS duration_seconds
                        FROM Cdr c
                        WHERE c.TenantId = :tenant_id
                          AND (c.CallerPhoneId = :phone_id OR c.ReceiverPhoneId = :phone_id)
                    ) durations
                    GROUP BY peer_id
                    """
                ),
                {"tenant_id": tenant_id, "phone_id": phone_id},
            )
        ).mappings().all()
        duration_by_peer = {int(row["peer_id"]): int(row["total_duration"] or 0) for row in rows}
        return [
            RelationshipItem(
                relationship_id=item.relationship_id,
                phone_a_id=item.phone_a_id,
                phone_b_id=item.phone_b_id,
                peer_phone_id=item.peer_phone_id,
                peer_number=item.peer_number,
                peer_label=item.peer_label,
                total_calls=item.total_calls,
                total_sms=item.total_sms,
                total_call_duration_seconds=duration_by_peer.get(item.peer_phone_id, item.total_call_duration_seconds),
                relationship_strength_score=item.relationship_strength_score,
                first_contact_at=item.first_contact_at,
                last_contact_at=item.last_contact_at,
            )
            for item in items
        ]

    async def _list_for_phone_from_activity(
        self,
        tenant_id: int,
        phone_id: int,
        page: PageRequest,
    ) -> PageResult[RelationshipItem]:
        """Derive peer relationships from Cdr/Sms when materialized rows are missing."""
        from sqlalchemy import text

        rows = (
            await self._session.execute(
                text(
                    """
                    SELECT
                        counterparty_id,
                        MAX(counterparty_number) AS counterparty_number,
                        SUM(call_count) AS total_calls,
                        SUM(sms_count) AS total_sms,
                        SUM(duration_seconds) AS total_duration
                    FROM (
                        SELECT
                            CASE WHEN c.CallerPhoneId = :phone_id THEN c.ReceiverPhoneId ELSE c.CallerPhoneId END AS counterparty_id,
                            CASE WHEN c.CallerPhoneId = :phone_id THEN c.ReceiverNumber ELSE c.CallerNumber END AS counterparty_number,
                            1 AS call_count,
                            0 AS sms_count,
                            c.DurationSeconds AS duration_seconds
                        FROM Cdr c
                        WHERE c.TenantId = :tenant_id
                          AND (c.CallerPhoneId = :phone_id OR c.ReceiverPhoneId = :phone_id)

                        UNION ALL

                        SELECT
                            CASE WHEN s.SenderPhoneId = :phone_id THEN s.RecipientPhoneId ELSE s.SenderPhoneId END,
                            CASE WHEN s.SenderPhoneId = :phone_id THEN s.RecipientNumber ELSE s.SenderNumber END,
                            0,
                            1,
                            0
                        FROM Sms s
                        WHERE s.TenantId = :tenant_id
                          AND (s.SenderPhoneId = :phone_id OR s.RecipientPhoneId = :phone_id)
                    ) activity
                    GROUP BY counterparty_id
                    ORDER BY (SUM(call_count) + SUM(sms_count)) DESC
                    """
                ),
                {"tenant_id": tenant_id, "phone_id": phone_id},
            )
        ).mappings().all()

        peer_ids = sorted({int(row["counterparty_id"]) for row in rows})
        total = len(peer_ids)
        page_peers = peer_ids[page.offset : page.offset + page.page_size]
        row_by_peer = {int(row["counterparty_id"]): row for row in rows}

        items = [
            RelationshipItem(
                relationship_id=phone_id * 1_000_000 + peer,
                phone_a_id=min(phone_id, peer),
                phone_b_id=max(phone_id, peer),
                peer_phone_id=peer,
                peer_number=str(row_by_peer[peer]["counterparty_number"] or peer),
                peer_label=None,
                total_calls=int(row_by_peer[peer]["total_calls"] or 0),
                total_sms=int(row_by_peer[peer]["total_sms"] or 0),
                total_call_duration_seconds=int(row_by_peer[peer]["total_duration"] or 0),
                relationship_strength_score=0,
                first_contact_at=None,
                last_contact_at=None,
            )
            for peer in page_peers
            if peer in row_by_peer
        ]
        return PageResult(
            items=await self._enrich_peer_details(tenant_id, phone_id, items),
            page=page.page,
            page_size=page.page_size,
            total=total,
        )

    async def get_counterparty_profile(
        self,
        tenant_id: int,
        owner_phone_id: int,
        counterparty_phone_id: int,
    ) -> CounterpartyProfile | None:
        """Full counterparty relationship profile with call and SMS detail tables."""
        peer = await self._session.scalar(
            select(PhoneModel).where(
                PhoneModel.tenant_id == tenant_id,
                PhoneModel.phone_id == counterparty_phone_id,
            )
        )
        if peer is None:
            return None

        pair_filter = or_(
            and_(
                CdrModel.caller_phone_id == owner_phone_id,
                CdrModel.receiver_phone_id == counterparty_phone_id,
            ),
            and_(
                CdrModel.caller_phone_id == counterparty_phone_id,
                CdrModel.receiver_phone_id == owner_phone_id,
            ),
        )
        cdr_rows = (
            await self._session.scalars(
                select(CdrModel)
                .where(CdrModel.tenant_id == tenant_id, pair_filter)
                .order_by(CdrModel.start_time.desc())
            )
        ).all()

        sms_pair_filter = or_(
            and_(
                SmsModel.sender_phone_id == owner_phone_id,
                SmsModel.recipient_phone_id == counterparty_phone_id,
            ),
            and_(
                SmsModel.sender_phone_id == counterparty_phone_id,
                SmsModel.recipient_phone_id == owner_phone_id,
            ),
        )
        sms_rows = (
            await self._session.scalars(
                select(SmsModel)
                .where(SmsModel.tenant_id == tenant_id, sms_pair_filter)
                .order_by(SmsModel.sent_date_time.desc())
            )
        ).all()

        rel_stmt = select(RelationshipModel).where(
            RelationshipModel.tenant_id == tenant_id,
            RelationshipModel.phone_a_id == min(owner_phone_id, counterparty_phone_id),
            RelationshipModel.phone_b_id == max(owner_phone_id, counterparty_phone_id),
        )
        rel_row = await self._session.scalar(rel_stmt)

        total_calls = len(cdr_rows)
        total_sms = len(sms_rows)
        strength = Decimal("0")
        last_contact_at: datetime | None = None

        if rel_row is not None:
            total_calls = rel_row.total_calls
            total_sms = rel_row.total_sms
            strength = rel_row.relationship_strength_score
            last_contact_at = rel_row.last_contact_at
        else:
            all_times = [row.start_time for row in cdr_rows] + [row.sent_date_time for row in sms_rows]
            if all_times:
                last_contact_at = max(all_times)

        calls = tuple(
            CounterpartyCallRecord(
                cdr_id=row.cdr_id,
                event_time=row.start_time,
                call_kind=self._resolve_call_kind(owner_phone_id, row),
                duration_seconds=row.duration_seconds,
            )
            for row in cdr_rows
        )
        sms_messages = tuple(
            CounterpartySmsRecord(
                sms_id=row.sms_id,
                event_time=row.sent_date_time,
                direction="SENT" if row.sender_phone_id == owner_phone_id else "RECEIVED",
                message_body=(row.message_body or "").strip() or None,
            )
            for row in sms_rows
        )

        strength_percent = min(100, max(0, int(float(strength) * 100)))

        return CounterpartyProfile(
            owner_phone_id=owner_phone_id,
            counterparty_phone_id=counterparty_phone_id,
            counterparty_number=peer.international_format,
            counterparty_label=peer.label,
            total_calls=total_calls,
            total_sms=total_sms,
            relationship_strength_score=strength,
            relationship_strength_percent=strength_percent,
            last_contact_at=last_contact_at,
            calls=calls,
            sms_messages=sms_messages,
        )

    @staticmethod
    def _resolve_call_kind(owner_phone_id: int, row: CdrModel) -> str:
        result = (row.call_result or "").upper()
        call_type = (row.call_type or "").upper()
        if row.duration_seconds == 0 or "MISSED" in result or "NO_ANSWER" in result or "MISSED" in call_type:
            return "MISSED"
        if row.caller_phone_id == owner_phone_id:
            return "OUTBOUND"
        return "INBOUND"


class AsyncRiskRepository:
    """Risk indicators and statistics queries."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_indicators(
        self,
        tenant_id: int,
        page: PageRequest,
        *,
        phone_id: int | None = None,
        severity: str | None = None,
    ) -> PageResult[RiskIndicatorItem]:
        stmt = select(RiskIndicatorModel).where(RiskIndicatorModel.tenant_id == tenant_id)
        if phone_id is not None:
            stmt = stmt.where(
                RiskIndicatorModel.source_type == "PHONE",
                RiskIndicatorModel.source_id == phone_id,
            )
        if severity:
            stmt = stmt.where(RiskIndicatorModel.severity == severity)
        try:
            total = await self._session.scalar(select(func.count()).select_from(stmt.subquery()))
            rows = (
                await self._session.scalars(
                    stmt.order_by(RiskIndicatorModel.risk_score.desc())
                    .offset(page.offset)
                    .limit(page.page_size)
                )
            ).all()
        except ProgrammingError:
            await self._session.rollback()
            return PageResult(items=[], page=page.page, page_size=page.page_size, total=0)
        items = [
            RiskIndicatorItem(
                risk_indicator_id=row.risk_indicator_id,
                source_type=row.source_type,
                source_id=row.source_id,
                related_phone_number=None,
                indicator_type=row.indicator_type,
                risk_score=row.risk_score,
                severity=row.severity,
                confidence_score=row.confidence_score,
                explanation=row.explanation,
                created_at=row.created_at,
            )
            for row in rows
        ]
        items = await self._enrich_risk_phone_numbers(tenant_id, items)
        return PageResult(items=items, page=page.page, page_size=page.page_size, total=int(total or 0))

    async def _enrich_risk_phone_numbers(
        self,
        tenant_id: int,
        items: list[RiskIndicatorItem],
    ) -> list[RiskIndicatorItem]:
        phone_ids = {item.source_id for item in items if item.source_type == "PHONE"}
        if not phone_ids:
            return items
        phones = (
            await self._session.scalars(
                select(PhoneModel).where(
                    PhoneModel.tenant_id == tenant_id,
                    PhoneModel.phone_id.in_(phone_ids),
                )
            )
        ).all()
        number_by_id = {phone.phone_id: phone.international_format for phone in phones}
        return [
            RiskIndicatorItem(
                risk_indicator_id=item.risk_indicator_id,
                source_type=item.source_type,
                source_id=item.source_id,
                related_phone_number=number_by_id.get(item.source_id) if item.source_type == "PHONE" else None,
                indicator_type=item.indicator_type,
                risk_score=item.risk_score,
                severity=item.severity,
                confidence_score=item.confidence_score,
                explanation=item.explanation,
                created_at=item.created_at,
            )
            for item in items
        ]

    async def list_statistics(
        self,
        tenant_id: int,
        page: PageRequest,
        *,
        phone_id: int | None = None,
    ) -> PageResult[RiskStatisticsItem]:
        stmt = select(RiskStatisticsModel).where(RiskStatisticsModel.tenant_id == tenant_id)
        if phone_id is not None:
            stmt = stmt.where(RiskStatisticsModel.phone_id == phone_id)
        try:
            total = await self._session.scalar(select(func.count()).select_from(stmt.subquery()))
            rows = (
                await self._session.scalars(
                    stmt.order_by(RiskStatisticsModel.risk_score.desc())
                    .offset(page.offset)
                    .limit(page.page_size)
                )
            ).all()
        except ProgrammingError:
            await self._session.rollback()
            return PageResult(items=[], page=page.page, page_size=page.page_size, total=0)
        items = [
            RiskStatisticsItem(
                statistic_id=row.statistic_id,
                phone_id=row.phone_id,
                relationship_id=row.relationship_id,
                risk_score=row.risk_score,
                anomaly_count=row.anomaly_count,
                high_risk_indicator_count=row.high_risk_indicator_count,
                period_start=row.period_start,
                period_end=row.period_end,
            )
            for row in rows
        ]
        return PageResult(items=items, page=page.page, page_size=page.page_size, total=int(total or 0))
