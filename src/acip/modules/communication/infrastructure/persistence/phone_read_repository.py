"""Async SQLAlchemy phone read repository."""

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from acip.modules.communication.application.dtos.communication_dtos import (
    PhoneListItem,
    PhoneSearchFilters,
)
from acip.modules.communication.application.ports.repositories import IPhoneReadRepository
from acip.shared_kernel.application.pagination import PageRequest, PageResult
from acip.modules.communication.infrastructure.phone_number_variants import phone_number_variants
from acip.shared_kernel.infrastructure.database.models.phone import PhoneModel


class AsyncPhoneReadRepository(IPhoneReadRepository):
    """SQL Server phone registry queries."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _apply_filters(self, filters: PhoneSearchFilters):
        stmt = select(PhoneModel).where(PhoneModel.tenant_id == filters.tenant_id)
        if filters.is_active is not None:
            stmt = stmt.where(PhoneModel.is_active == filters.is_active)
        if filters.international_format:
            stmt = stmt.where(PhoneModel.international_format == filters.international_format)
        if filters.query:
            pattern = f"%{filters.query}%"
            stmt = stmt.where(
                or_(
                    PhoneModel.original_number.ilike(pattern),
                    PhoneModel.normalized_number.ilike(pattern),
                    PhoneModel.international_format.ilike(pattern),
                    PhoneModel.display_name.ilike(pattern),
                    PhoneModel.label.ilike(pattern),
                )
            )
        return stmt

    async def search(self, filters: PhoneSearchFilters, page: PageRequest) -> PageResult[PhoneListItem]:
        base = self._apply_filters(filters)
        total = await self._session.scalar(select(func.count()).select_from(base.subquery()))
        stmt = base.order_by(PhoneModel.phone_id.desc()).offset(page.offset).limit(page.page_size)
        rows = (await self._session.scalars(stmt)).all()
        items = [
            PhoneListItem(
                phone_id=row.phone_id,
                original_number=row.original_number,
                normalized_number=row.normalized_number,
                international_format=row.international_format,
                country_code=row.country_code,
                label=row.label,
                is_active=row.is_active,
            )
            for row in rows
        ]
        return PageResult(items=items, page=page.page, page_size=page.page_size, total=int(total or 0))

    async def get_by_id(self, tenant_id: int, phone_id: int) -> PhoneListItem | None:
        stmt = select(PhoneModel).where(PhoneModel.tenant_id == tenant_id, PhoneModel.phone_id == phone_id)
        row = await self._session.scalar(stmt)
        if row is None:
            return None
        return PhoneListItem(
            phone_id=row.phone_id,
            original_number=row.original_number,
            normalized_number=row.normalized_number,
            international_format=row.international_format,
            country_code=row.country_code,
            label=row.label,
            is_active=row.is_active,
        )

    async def get_by_number(self, tenant_id: int, raw_number: str) -> PhoneListItem | None:
        variants = phone_number_variants(raw_number)
        if not variants:
            return None
        stmt = select(PhoneModel).where(
            PhoneModel.tenant_id == tenant_id,
            or_(
                PhoneModel.international_format.in_(variants),
                PhoneModel.normalized_number.in_(variants),
                PhoneModel.original_number.in_(variants),
            ),
        )
        row = await self._session.scalar(stmt)
        if row is None:
            return None
        return PhoneListItem(
            phone_id=row.phone_id,
            original_number=row.original_number,
            normalized_number=row.normalized_number,
            international_format=row.international_format,
            country_code=row.country_code,
            label=row.label,
            is_active=row.is_active,
        )
