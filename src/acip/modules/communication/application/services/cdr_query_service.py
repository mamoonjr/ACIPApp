"""CDR query application service."""

from acip.modules.communication.application.dtos.communication_dtos import (
    CdrDetail,
    CdrListItem,
    CdrSearchFilters,
)
from acip.modules.communication.application.ports.repositories import ICdrReadRepository
from acip.shared_kernel.application.pagination import PageRequest, PageResult
from acip.shared_kernel.domain.exceptions import NotFoundError


class CdrQueryService:
    """Read-side CDR operations."""

    def __init__(self, repository: ICdrReadRepository) -> None:
        self._repository = repository

    async def search(self, filters: CdrSearchFilters, page: PageRequest) -> PageResult[CdrListItem]:
        return await self._repository.search(filters, page)

    async def get_detail(self, tenant_id: int, cdr_id: int) -> CdrDetail:
        detail = await self._repository.get_detail(tenant_id, cdr_id)
        if detail is None:
            raise NotFoundError("CDR", cdr_id)
        return detail
