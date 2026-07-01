"""CDR query API routes."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from acip.modules.communication.application.dtos.communication_dtos import CdrSearchFilters
from acip.modules.communication.application.services.cdr_query_service import CdrQueryService
from acip.modules.communication.presentation.schemas.communication_schemas import (
    CdrDetailSchema,
    CdrListItemSchema,
)
from acip.modules.identity.domain.services.interfaces import AccessTokenClaims
from acip.modules.identity.presentation.permissions import require_permission
from acip.presentation.api.dependencies.async_db import get_cdr_query_service
from acip.presentation.responses import ApiResponse, PaginationMeta
from acip.shared_kernel.application.pagination import PageRequest

router = APIRouter(prefix="/cdr", tags=["CDR"])

RequireCdrRead = Annotated[AccessTokenClaims, Depends(require_permission("cdr.read"))]


@router.get("", response_model=ApiResponse[list[CdrListItemSchema]])
async def list_cdr(
    claims: RequireCdrRead,
    service: CdrQueryService = Depends(get_cdr_query_service),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    caller_number: str | None = None,
    receiver_number: str | None = None,
    phone_id: int | None = None,
    start_from: datetime | None = None,
    start_to: datetime | None = None,
    call_direction: str | None = None,
) -> ApiResponse[list[CdrListItemSchema]]:
    """Search CDR records for the current tenant."""
    result = await service.search(
        CdrSearchFilters(
            tenant_id=claims.tenant_id,
            caller_number=caller_number,
            receiver_number=receiver_number,
            phone_id=phone_id,
            start_from=start_from,
            start_to=start_to,
            call_direction=call_direction,
        ),
        PageRequest(page=page, page_size=page_size),
    )
    return ApiResponse(
        data=[CdrListItemSchema.model_validate(item.__dict__) for item in result.items],
        meta=PaginationMeta(page=result.page, page_size=result.page_size, total=result.total),
    )


@router.get("/{cdr_id}", response_model=ApiResponse[CdrDetailSchema])
async def get_cdr(
    cdr_id: int,
    claims: RequireCdrRead,
    service: CdrQueryService = Depends(get_cdr_query_service),
) -> ApiResponse[CdrDetailSchema]:
    """Get CDR detail by id."""
    detail = await service.get_detail(claims.tenant_id, cdr_id)
    return ApiResponse(data=CdrDetailSchema.model_validate(detail.__dict__))
