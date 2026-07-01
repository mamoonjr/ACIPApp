"""Phone search application service."""

from acip.modules.communication.application.dtos.communication_dtos import PhoneListItem, PhoneSearchFilters
from acip.modules.communication.application.ports.repositories import IPhoneReadRepository
from acip.shared_kernel.application.pagination import PageRequest, PageResult
from acip.shared_kernel.domain.exceptions import NotFoundError
from acip.shared_kernel.presentation.phone_masking import mask_phone_number


class PhoneSearchService:
    """Phone registry search with optional masking."""

    def __init__(self, repository: IPhoneReadRepository) -> None:
        self._repository = repository

    async def search(
        self,
        filters: PhoneSearchFilters,
        page: PageRequest,
        *,
        mask_numbers: bool,
    ) -> PageResult[PhoneListItem]:
        result = await self._repository.search(filters, page)
        if not mask_numbers:
            return result
        return PageResult(
            items=[self._mask_item(item) for item in result.items],
            page=result.page,
            page_size=result.page_size,
            total=result.total,
        )

    async def get_by_id(self, tenant_id: int, phone_id: int, *, mask_numbers: bool) -> PhoneListItem:
        phone = await self._repository.get_by_id(tenant_id, phone_id)
        if phone is None:
            raise NotFoundError("Phone", phone_id)
        return self._mask_item(phone) if mask_numbers else phone

    async def lookup_by_number(
        self,
        tenant_id: int,
        raw_number: str,
        *,
        mask_numbers: bool,
    ) -> PhoneListItem:
        phone = await self._repository.get_by_number(tenant_id, raw_number)
        if phone is None:
            raise NotFoundError("Phone", raw_number)
        return self._mask_item(phone) if mask_numbers else phone

    async def resolve_ref(
        self,
        tenant_id: int,
        ref: str,
        *,
        mask_numbers: bool,
    ) -> PhoneListItem:
        """Resolve a phone registry ref — numeric ID or phone number."""
        trimmed = ref.strip()
        if trimmed.isdigit() and len(trimmed) <= 8:
            phone = await self._repository.get_by_id(tenant_id, int(trimmed))
            if phone is not None:
                return self._mask_item(phone) if mask_numbers else phone
        return await self.lookup_by_number(tenant_id, trimmed, mask_numbers=mask_numbers)

    def _mask_item(self, item: PhoneListItem) -> PhoneListItem:
        return PhoneListItem(
            phone_id=item.phone_id,
            original_number=mask_phone_number(item.original_number),
            normalized_number=mask_phone_number(item.normalized_number),
            international_format=mask_phone_number(item.international_format),
            country_code=item.country_code,
            label=item.label,
            is_active=item.is_active,
        )
