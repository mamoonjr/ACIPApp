"""SMS query API routes."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from acip.modules.communication.application.dtos.communication_dtos import SmsSearchFilters
from acip.modules.communication.application.services.sms_query_service import SmsQueryService
from acip.modules.communication.presentation.schemas.communication_schemas import SmsListItemSchema
from acip.modules.identity.domain.services.interfaces import AccessTokenClaims
from acip.modules.identity.presentation.permissions import require_permission
from acip.presentation.api.dependencies.async_db import get_sms_query_service
from acip.presentation.responses import ApiResponse, PaginationMeta
from acip.shared_kernel.application.pagination import PageRequest

router = APIRouter(prefix="/sms", tags=["SMS"])

RequireSmsRead = Annotated[AccessTokenClaims, Depends(require_permission("sms.read"))]


def _can_read_body(claims: AccessTokenClaims) -> bool:
    return "sms.read_body" in claims.permissions


@router.get("", response_model=ApiResponse[list[SmsListItemSchema]])
async def list_sms(
    claims: RequireSmsRead,
    service: SmsQueryService = Depends(get_sms_query_service),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    sender_number: str | None = None,
    recipient_number: str | None = None,
    phone_id: int | None = None,
    sent_from: datetime | None = None,
    sent_to: datetime | None = None,
) -> ApiResponse[list[SmsListItemSchema]]:
    """Search SMS records for the current tenant."""
    result = await service.search(
        SmsSearchFilters(
            tenant_id=claims.tenant_id,
            sender_number=sender_number,
            recipient_number=recipient_number,
            phone_id=phone_id,
            sent_from=sent_from,
            sent_to=sent_to,
        ),
        PageRequest(page=page, page_size=page_size),
        include_body=_can_read_body(claims),
    )
    return ApiResponse(
        data=[SmsListItemSchema.model_validate(item.__dict__) for item in result.items],
        meta=PaginationMeta(page=result.page, page_size=result.page_size, total=result.total),
    )


@router.get("/{sms_id}", response_model=ApiResponse[SmsListItemSchema])
async def get_sms(
    sms_id: int,
    claims: RequireSmsRead,
    service: SmsQueryService = Depends(get_sms_query_service),
) -> ApiResponse[SmsListItemSchema]:
    """Get SMS detail by id."""
    detail = await service.get_detail(
        claims.tenant_id,
        sms_id,
        include_body=_can_read_body(claims),
    )
    return ApiResponse(data=SmsListItemSchema.model_validate(detail.__dict__))
