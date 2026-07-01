"""Phone search API routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from acip.modules.communication.application.dtos.communication_dtos import PhoneSearchFilters
from acip.modules.communication.application.services.phone_search_service import PhoneSearchService
from acip.modules.communication.presentation.schemas.communication_schemas import PhoneListItemSchema
from acip.modules.identity.domain.services.interfaces import AccessTokenClaims
from acip.modules.identity.presentation.permissions import require_permission
from acip.presentation.api.dependencies.async_db import get_phone_search_service
from acip.presentation.responses import ApiResponse, PaginationMeta
from acip.shared_kernel.application.pagination import PageRequest

router = APIRouter(prefix="/phones", tags=["Phones"])

RequirePhonesRead = Annotated[AccessTokenClaims, Depends(require_permission("phones.read"))]
RequirePhonesMasked = Annotated[AccessTokenClaims, Depends(require_permission("phones.read_masked"))]


@router.get("/search", response_model=ApiResponse[list[PhoneListItemSchema]])
async def search_phones(
    claims: RequirePhonesRead,
    service: PhoneSearchService = Depends(get_phone_search_service),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    q: str | None = Query(default=None, description="Search query"),
    international_format: str | None = None,
) -> ApiResponse[list[PhoneListItemSchema]]:
    """Search phone registry (full numbers — requires phones.read)."""
    result = await service.search(
        PhoneSearchFilters(tenant_id=claims.tenant_id, query=q, international_format=international_format),
        PageRequest(page=page, page_size=page_size),
        mask_numbers=False,
    )
    return ApiResponse(
        data=[PhoneListItemSchema.model_validate(item.__dict__) for item in result.items],
        meta=PaginationMeta(page=result.page, page_size=result.page_size, total=result.total),
    )


@router.get("/search/masked", response_model=ApiResponse[list[PhoneListItemSchema]])
async def search_phones_masked(
    claims: RequirePhonesMasked,
    service: PhoneSearchService = Depends(get_phone_search_service),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    q: str | None = None,
) -> ApiResponse[list[PhoneListItemSchema]]:
    """Search phone registry with masked numbers."""
    result = await service.search(
        PhoneSearchFilters(tenant_id=claims.tenant_id, query=q),
        PageRequest(page=page, page_size=page_size),
        mask_numbers=True,
    )
    return ApiResponse(
        data=[PhoneListItemSchema.model_validate(item.__dict__) for item in result.items],
        meta=PaginationMeta(page=result.page, page_size=result.page_size, total=result.total),
    )


@router.get("/lookup", response_model=ApiResponse[PhoneListItemSchema])
async def lookup_phone_by_number(
    claims: RequirePhonesRead,
    service: PhoneSearchService = Depends(get_phone_search_service),
    number: str = Query(..., min_length=3, description="Phone number in any common format"),
) -> ApiResponse[PhoneListItemSchema]:
    """Resolve a phone number to registry metadata including phone_id."""
    phone = await service.lookup_by_number(claims.tenant_id, number, mask_numbers=False)
    return ApiResponse(data=PhoneListItemSchema.model_validate(phone.__dict__))


@router.get("/resolve/{ref:path}", response_model=ApiResponse[PhoneListItemSchema])
async def resolve_phone_ref(
    ref: str,
    claims: RequirePhonesRead,
    service: PhoneSearchService = Depends(get_phone_search_service),
) -> ApiResponse[PhoneListItemSchema]:
    """Resolve phone ID or number (e.g. 36, 962796805703, +962796805703)."""
    phone = await service.resolve_ref(claims.tenant_id, ref, mask_numbers=False)
    return ApiResponse(data=PhoneListItemSchema.model_validate(phone.__dict__))


@router.get("/{phone_id}", response_model=ApiResponse[PhoneListItemSchema])
async def get_phone(
    phone_id: int,
    claims: RequirePhonesRead,
    service: PhoneSearchService = Depends(get_phone_search_service),
) -> ApiResponse[PhoneListItemSchema]:
    """Get phone by id."""
    phone = await service.get_by_id(claims.tenant_id, phone_id, mask_numbers=False)
    return ApiResponse(data=PhoneListItemSchema.model_validate(phone.__dict__))
