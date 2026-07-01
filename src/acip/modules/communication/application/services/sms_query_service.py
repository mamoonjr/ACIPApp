"""SMS query application service."""

from acip.modules.communication.application.dtos.communication_dtos import SmsListItem, SmsSearchFilters
from acip.modules.communication.application.ports.repositories import ISmsReadRepository
from acip.shared_kernel.application.pagination import PageRequest, PageResult
from acip.shared_kernel.domain.exceptions import NotFoundError


class SmsQueryService:
    """Read-side SMS operations with optional body redaction."""

    def __init__(self, repository: ISmsReadRepository) -> None:
        self._repository = repository

    async def search(
        self,
        filters: SmsSearchFilters,
        page: PageRequest,
        *,
        include_body: bool,
    ) -> PageResult[SmsListItem]:
        result = await self._repository.search(filters, page)
        if include_body:
            return result
        redacted = [
            SmsListItem(
                sms_id=item.sms_id,
                sender_number=item.sender_number,
                recipient_number=item.recipient_number,
                sent_date_time=item.sent_date_time,
                message_direction=item.message_direction,
                character_count=item.character_count,
                delivery_status=item.delivery_status,
                message_body=None,
            )
            for item in result.items
        ]
        return PageResult(
            items=redacted,
            page=result.page,
            page_size=result.page_size,
            total=result.total,
        )

    async def get_detail(self, tenant_id: int, sms_id: int, *, include_body: bool) -> SmsListItem:
        detail = await self._repository.get_detail(tenant_id, sms_id)
        if detail is None:
            raise NotFoundError("SMS", sms_id)
        if include_body:
            return detail
        return SmsListItem(
            sms_id=detail.sms_id,
            sender_number=detail.sender_number,
            recipient_number=detail.recipient_number,
            sent_date_time=detail.sent_date_time,
            message_direction=detail.message_direction,
            character_count=detail.character_count,
            delivery_status=detail.delivery_status,
            message_body=None,
        )
