"""Async SQLAlchemy CDR read repository."""

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from acip.modules.communication.application.dtos.communication_dtos import (
    CdrDetail,
    CdrListItem,
    CdrSearchFilters,
)
from acip.modules.communication.application.ports.repositories import ICdrReadRepository
from acip.shared_kernel.application.pagination import PageRequest, PageResult
from acip.shared_kernel.infrastructure.database.models.cdr import CdrModel


class AsyncCdrReadRepository(ICdrReadRepository):
    """SQL Server CDR queries."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _apply_filters(self, filters: CdrSearchFilters):
        stmt = select(CdrModel).where(CdrModel.tenant_id == filters.tenant_id)
        if filters.caller_number:
            stmt = stmt.where(CdrModel.caller_number.ilike(f"%{filters.caller_number}%"))
        if filters.receiver_number:
            stmt = stmt.where(CdrModel.receiver_number.ilike(f"%{filters.receiver_number}%"))
        if filters.phone_id is not None:
            stmt = stmt.where(
                or_(
                    CdrModel.caller_phone_id == filters.phone_id,
                    CdrModel.receiver_phone_id == filters.phone_id,
                )
            )
        if filters.start_from:
            stmt = stmt.where(CdrModel.start_time >= filters.start_from)
        if filters.start_to:
            stmt = stmt.where(CdrModel.start_time <= filters.start_to)
        if filters.call_direction:
            stmt = stmt.where(CdrModel.call_direction == filters.call_direction)
        return stmt

    async def search(self, filters: CdrSearchFilters, page: PageRequest) -> PageResult[CdrListItem]:
        base = self._apply_filters(filters)
        total = await self._session.scalar(select(func.count()).select_from(base.subquery()))
        stmt = (
            base.order_by(CdrModel.start_time.desc())
            .offset(page.offset)
            .limit(page.page_size)
        )
        rows = (await self._session.scalars(stmt)).all()
        items = [
            CdrListItem(
                cdr_id=row.cdr_id,
                call_id=row.call_id,
                caller_number=row.caller_number,
                receiver_number=row.receiver_number,
                start_time=row.start_time,
                duration_seconds=row.duration_seconds,
                call_direction=row.call_direction,
                source_system=row.source_system,
            )
            for row in rows
        ]
        return PageResult(items=items, page=page.page, page_size=page.page_size, total=int(total or 0))

    async def get_detail(self, tenant_id: int, cdr_id: int) -> CdrDetail | None:
        stmt = select(CdrModel).where(CdrModel.tenant_id == tenant_id, CdrModel.cdr_id == cdr_id)
        row = await self._session.scalar(stmt)
        if row is None:
            return None
        return CdrDetail(
            cdr_id=row.cdr_id,
            call_id=row.call_id,
            caller_number=row.caller_number,
            receiver_number=row.receiver_number,
            start_time=row.start_time,
            duration_seconds=row.duration_seconds,
            call_direction=row.call_direction,
            source_system=row.source_system,
            end_time=row.end_time,
            call_type=row.call_type,
            call_result=row.call_result,
            operator=row.operator,
            record_hash_hex=row.record_hash.hex(),
        )
