"""Investigation API routes — timeline, relationships, risk."""

from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from acip.modules.identity.domain.services.interfaces import AccessTokenClaims
from acip.modules.identity.presentation.permissions import require_permission
from acip.modules.investigation.infrastructure.persistence.investigation_repositories import (
    AsyncRelationshipRepository,
    AsyncRiskRepository,
    AsyncTimelineRepository,
)
from acip.presentation.api.dependencies.async_db import (
    get_relationship_repository,
    get_risk_repository,
    get_timeline_repository,
)
from acip.presentation.responses import ApiResponse, PaginationMeta
from acip.shared_kernel.application.pagination import PageRequest
from acip.shared_kernel.domain.exceptions import NotFoundError

router = APIRouter(tags=["Investigation"])

RequireGraphRead = Annotated[AccessTokenClaims, Depends(require_permission("graph.read"))]
RequireRiskRead = Annotated[AccessTokenClaims, Depends(require_permission("risk.read"))]


class TimelineEventSchema(BaseModel):
    event_id: str
    event_type: str
    direction: str
    counterparty_number: str
    caller_number: str
    receiver_number: str
    event_time: datetime
    summary: str
    source_id: int
    duration_seconds: int | None = None
    message_body: str | None = None


class RelationshipSchema(BaseModel):
    relationship_id: int
    phone_a_id: int
    phone_b_id: int
    peer_phone_id: int
    peer_number: str
    peer_label: str | None
    total_calls: int
    total_sms: int
    total_call_duration_seconds: int
    relationship_strength_score: Decimal
    first_contact_at: datetime | None
    last_contact_at: datetime | None


class RiskIndicatorSchema(BaseModel):
    risk_indicator_id: int
    source_type: str
    source_id: int
    related_phone_number: str | None = None
    indicator_type: str
    risk_score: Decimal
    severity: str
    confidence_score: Decimal
    explanation: str
    created_at: datetime


class CounterpartyCallSchema(BaseModel):
    cdr_id: int
    event_time: datetime
    call_kind: str
    duration_seconds: int


class CounterpartySmsSchema(BaseModel):
    sms_id: int
    event_time: datetime
    direction: str
    message_body: str | None = None


class CounterpartyProfileSchema(BaseModel):
    owner_phone_id: int
    counterparty_phone_id: int
    counterparty_number: str
    counterparty_label: str | None
    total_calls: int
    total_sms: int
    relationship_strength_score: Decimal
    relationship_strength_percent: int
    last_contact_at: datetime | None
    calls: list[CounterpartyCallSchema]
    sms_messages: list[CounterpartySmsSchema]


@router.get("/timeline/{phone_id}", response_model=ApiResponse[list[TimelineEventSchema]])
async def get_phone_timeline(
    phone_id: int,
    claims: RequireGraphRead,
    repo: AsyncTimelineRepository = Depends(get_timeline_repository),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    start_from: datetime | None = None,
    start_to: datetime | None = None,
) -> ApiResponse[list[TimelineEventSchema]]:
    """Unified CDR + SMS timeline for a phone."""
    result = await repo.get_timeline(
        claims.tenant_id,
        phone_id,
        start_from=start_from,
        start_to=start_to,
        page=PageRequest(page=page, page_size=page_size),
    )
    return ApiResponse(
        data=[TimelineEventSchema.model_validate(item.__dict__) for item in result.items],
        meta=PaginationMeta(page=result.page, page_size=result.page_size, total=result.total),
    )


@router.get("/relationships/{phone_id}", response_model=ApiResponse[list[RelationshipSchema]])
async def list_relationships(
    phone_id: int,
    claims: RequireGraphRead,
    repo: AsyncRelationshipRepository = Depends(get_relationship_repository),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
) -> ApiResponse[list[RelationshipSchema]]:
    """List relationships for a phone ordered by strength."""
    result = await repo.list_for_phone(claims.tenant_id, phone_id, PageRequest(page=page, page_size=page_size))
    return ApiResponse(
        data=[RelationshipSchema.model_validate(item.__dict__) for item in result.items],
        meta=PaginationMeta(page=result.page, page_size=result.page_size, total=result.total),
    )


@router.get(
    "/relationships/{phone_id}/counterparty/{counterparty_phone_id}",
    response_model=ApiResponse[CounterpartyProfileSchema],
)
async def get_counterparty_profile(
    phone_id: int,
    counterparty_phone_id: int,
    claims: RequireGraphRead,
    repo: AsyncRelationshipRepository = Depends(get_relationship_repository),
) -> ApiResponse[CounterpartyProfileSchema]:
    """Detailed counterparty profile with call and SMS tables."""
    profile = await repo.get_counterparty_profile(
        claims.tenant_id,
        phone_id,
        counterparty_phone_id,
    )
    if profile is None:
        raise NotFoundError("Phone", counterparty_phone_id)
    return ApiResponse(data=CounterpartyProfileSchema.model_validate(asdict(profile)))


@router.get("/risk/indicators", response_model=ApiResponse[list[RiskIndicatorSchema]])
async def list_risk_indicators(
    claims: RequireRiskRead,
    repo: AsyncRiskRepository = Depends(get_risk_repository),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    phone_id: int | None = None,
    severity: str | None = None,
) -> ApiResponse[list[RiskIndicatorSchema]]:
    """List risk indicators for the tenant."""
    result = await repo.list_indicators(
        claims.tenant_id,
        PageRequest(page=page, page_size=page_size),
        phone_id=phone_id,
        severity=severity,
    )
    return ApiResponse(
        data=[RiskIndicatorSchema.model_validate(item.__dict__) for item in result.items],
        meta=PaginationMeta(page=result.page, page_size=result.page_size, total=result.total),
    )
