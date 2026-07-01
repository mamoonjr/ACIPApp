"""Communication repository port interfaces."""

from abc import ABC, abstractmethod

from acip.modules.communication.application.dtos.communication_dtos import (
    CdrDetail,
    CdrListItem,
    CdrSearchFilters,
    PhoneListItem,
    PhoneSearchFilters,
    SmsListItem,
    SmsSearchFilters,
)
from acip.shared_kernel.application.pagination import PageRequest, PageResult


class ICdrReadRepository(ABC):
    """CDR read-side repository."""

    @abstractmethod
    async def search(self, filters: CdrSearchFilters, page: PageRequest) -> PageResult[CdrListItem]:
        ...

    @abstractmethod
    async def get_detail(self, tenant_id: int, cdr_id: int) -> CdrDetail | None:
        ...


class ISmsReadRepository(ABC):
    """SMS read-side repository."""

    @abstractmethod
    async def search(self, filters: SmsSearchFilters, page: PageRequest) -> PageResult[SmsListItem]:
        ...

    @abstractmethod
    async def get_detail(self, tenant_id: int, sms_id: int) -> SmsListItem | None:
        ...


class IPhoneReadRepository(ABC):
    """Phone registry read-side repository."""

    @abstractmethod
    async def search(self, filters: PhoneSearchFilters, page: PageRequest) -> PageResult[PhoneListItem]:
        ...

    @abstractmethod
    async def get_by_id(self, tenant_id: int, phone_id: int) -> PhoneListItem | None:
        ...

    @abstractmethod
    async def get_by_number(self, tenant_id: int, raw_number: str) -> PhoneListItem | None:
        ...
