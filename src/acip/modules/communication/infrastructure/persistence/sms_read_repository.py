"""Async SQLAlchemy SMS read repository."""

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from acip.modules.communication.application.dtos.communication_dtos import (
    SmsListItem,
    SmsSearchFilters,
)
from acip.modules.communication.application.ports.repositories import ISmsReadRepository
from acip.shared_kernel.application.pagination import PageRequest, PageResult
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel


class AsyncSmsReadRepository(ISmsReadRepository):
    """SQL Server SMS queries."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _apply_filters(self, filters: SmsSearchFilters):
        stmt = select(SmsModel).where(SmsModel.tenant_id == filters.tenant_id)
        if filters.sender_number:
            stmt = stmt.where(SmsModel.sender_number.ilike(f"%{filters.sender_number}%"))
        if filters.recipient_number:
            stmt = stmt.where(SmsModel.recipient_number.ilike(f"%{filters.recipient_number}%"))
        if filters.phone_id is not None:
            stmt = stmt.where(
                or_(
                    SmsModel.sender_phone_id == filters.phone_id,
                    SmsModel.recipient_phone_id == filters.phone_id,
                )
            )
        if filters.sent_from:
            stmt = stmt.where(SmsModel.sent_date_time >= filters.sent_from)
        if filters.sent_to:
            stmt = stmt.where(SmsModel.sent_date_time <= filters.sent_to)
        return stmt

    async def search(self, filters: SmsSearchFilters, page: PageRequest) -> PageResult[SmsListItem]:
        base = self._apply_filters(filters)
        total = await self._session.scalar(select(func.count()).select_from(base.subquery()))
        stmt = (
            base.order_by(SmsModel.sent_date_time.desc())
            .offset(page.offset)
            .limit(page.page_size)
        )
        rows = (await self._session.scalars(stmt)).all()
        items = [
            SmsListItem(
                sms_id=row.sms_id,
                sender_number=row.sender_number,
                recipient_number=row.recipient_number,
                sent_date_time=row.sent_date_time,
                message_direction=row.message_direction,
                character_count=row.character_count,
                delivery_status=row.delivery_status,
                message_body=row.message_body,
            )
            for row in rows
        ]
        return PageResult(items=items, page=page.page, page_size=page.page_size, total=int(total or 0))

    async def get_detail(self, tenant_id: int, sms_id: int) -> SmsListItem | None:
        stmt = select(SmsModel).where(SmsModel.tenant_id == tenant_id, SmsModel.sms_id == sms_id)
        row = await self._session.scalar(stmt)
        if row is None:
            return None
        return SmsListItem(
            sms_id=row.sms_id,
            sender_number=row.sender_number,
            recipient_number=row.recipient_number,
            sent_date_time=row.sent_date_time,
            message_direction=row.message_direction,
            character_count=row.character_count,
            delivery_status=row.delivery_status,
            message_body=row.message_body,
        )
