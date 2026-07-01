from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from acip.shared_kernel.application.pagination import PageRequest, PageResult
from acip.shared_kernel.infrastructure.database.models.cdr import CdrModel
from acip.shared_kernel.infrastructure.database.models.import_job import ImportJobModel
from acip.shared_kernel.infrastructure.database.models.phone import PhoneModel
from acip.shared_kernel.infrastructure.database.models.relationship import (
    CommunicationStatisticsModel,
    PhoneDailyStatisticsModel,
)
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel


@dataclass(frozen=True)
class PhoneDailyStatItem:
    statistic_id: int
    phone_id: int
    statistic_date: date
    total_calls: int
    total_sms: int
    unique_contacts: int


@dataclass(frozen=True)
class CommunicationStatItem:
    statistic_id: int
    period_type: str
    period_start: date
    period_end: date
    total_calls: int
    total_sms: int
    unique_phones: int
    avg_call_duration_seconds: Decimal


@dataclass(frozen=True)
class DashboardSummary:
    total_cdr: int
    total_sms: int
    total_phones: int
    total_import_jobs: int
    completed_import_jobs: int
    period_days: int
    period_cdr: int
    period_sms: int
    unique_senders: int
    generated_at: datetime


class AsyncStatisticsRepository:
    """Materialized statistics queries."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def phone_daily(
        self,
        tenant_id: int,
        page: PageRequest,
        *,
        phone_id: int | None = None,
    ) -> PageResult[PhoneDailyStatItem]:
        stmt = select(PhoneDailyStatisticsModel).where(PhoneDailyStatisticsModel.tenant_id == tenant_id)
        if phone_id is not None:
            stmt = stmt.where(PhoneDailyStatisticsModel.phone_id == phone_id)
        total = await self._session.scalar(select(func.count()).select_from(stmt.subquery()))
        rows = (
            await self._session.scalars(
                stmt.order_by(PhoneDailyStatisticsModel.statistic_date.desc())
                .offset(page.offset)
                .limit(page.page_size)
            )
        ).all()
        items = [
            PhoneDailyStatItem(
                statistic_id=row.statistic_id,
                phone_id=row.phone_id,
                statistic_date=row.statistic_date,
                total_calls=row.total_calls,
                total_sms=row.total_sms,
                unique_contacts=row.unique_contacts,
            )
            for row in rows
        ]
        return PageResult(items=items, page=page.page, page_size=page.page_size, total=int(total or 0))

    async def communication(
        self,
        tenant_id: int,
        page: PageRequest,
    ) -> PageResult[CommunicationStatItem]:
        stmt = select(CommunicationStatisticsModel).where(
            CommunicationStatisticsModel.tenant_id == tenant_id
        )
        total = await self._session.scalar(select(func.count()).select_from(stmt.subquery()))
        rows = (
            await self._session.scalars(
                stmt.order_by(CommunicationStatisticsModel.period_start.desc())
                .offset(page.offset)
                .limit(page.page_size)
            )
        ).all()
        items = [
            CommunicationStatItem(
                statistic_id=row.statistic_id,
                period_type=row.period_type,
                period_start=row.period_start,
                period_end=row.period_end,
                total_calls=row.total_calls,
                total_sms=row.total_sms,
                unique_phones=row.unique_phones,
                avg_call_duration_seconds=row.avg_call_duration_seconds,
            )
            for row in rows
        ]
        return PageResult(items=items, page=page.page, page_size=page.page_size, total=int(total or 0))


class AsyncDashboardRepository:
    """Live aggregate counts for dashboard KPIs."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _safe_count(self, stmt) -> int:
        """Return 0 when a table is not yet provisioned (partial dev schema)."""
        try:
            return int(await self._session.scalar(stmt) or 0)
        except ProgrammingError:
            await self._session.rollback()
            return 0

    async def get_summary(self, tenant_id: int, *, period_days: int = 30) -> DashboardSummary:
        total_cdr = await self._safe_count(
            select(func.count()).select_from(CdrModel).where(CdrModel.tenant_id == tenant_id)
        )
        total_sms = await self._safe_count(
            select(func.count()).select_from(SmsModel).where(SmsModel.tenant_id == tenant_id)
        )
        total_phones = await self._safe_count(
            select(func.count()).select_from(PhoneModel).where(PhoneModel.tenant_id == tenant_id)
        )
        total_imports = await self._safe_count(
            select(func.count()).select_from(ImportJobModel).where(ImportJobModel.tenant_id == tenant_id)
        )
        completed_imports = await self._safe_count(
            select(func.count())
            .select_from(ImportJobModel)
            .where(ImportJobModel.tenant_id == tenant_id, ImportJobModel.status == "COMPLETED")
        )

        since = datetime.now(UTC) - timedelta(days=period_days)
        period_cdr = await self._safe_count(
            select(func.count())
            .select_from(CdrModel)
            .where(CdrModel.tenant_id == tenant_id, CdrModel.start_time >= since)
        )
        period_sms = await self._safe_count(
            select(func.count())
            .select_from(SmsModel)
            .where(SmsModel.tenant_id == tenant_id, SmsModel.sent_date_time >= since)
        )
        unique_senders = await self._safe_count(
            select(func.count(func.distinct(SmsModel.sender_phone_id))).where(
                SmsModel.tenant_id == tenant_id,
                SmsModel.sent_date_time >= since,
            )
        )

        return DashboardSummary(
            total_cdr=int(total_cdr or 0),
            total_sms=int(total_sms or 0),
            total_phones=int(total_phones or 0),
            total_import_jobs=int(total_imports or 0),
            completed_import_jobs=int(completed_imports or 0),
            period_days=period_days,
            period_cdr=int(period_cdr or 0),
            period_sms=int(period_sms or 0),
            unique_senders=int(unique_senders or 0),
            generated_at=datetime.now(UTC),
        )
