"""Analytics API routes — statistics and dashboard."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from acip.modules.analytics.infrastructure.persistence.analytics_repositories import (
    AsyncDashboardRepository,
    AsyncStatisticsRepository,
)
from acip.modules.analytics.infrastructure.workers.celery_dispatcher import CeleryStatsRefreshDispatcher
from acip.modules.identity.domain.services.interfaces import AccessTokenClaims
from acip.modules.identity.presentation.permissions import require_permission
from acip.presentation.api.dependencies.async_db import get_dashboard_repository, get_statistics_repository
from acip.presentation.responses import ApiResponse, PaginationMeta
from acip.shared_kernel.application.pagination import PageRequest

router = APIRouter(tags=["Analytics"])

RequireAnalyticsRead = Annotated[AccessTokenClaims, Depends(require_permission("analytics.read"))]
RequireAnalyticsRefresh = Annotated[AccessTokenClaims, Depends(require_permission("analytics.refresh"))]


class PhoneDailyStatSchema(BaseModel):
    statistic_id: int
    phone_id: int
    statistic_date: date
    total_calls: int
    total_sms: int
    unique_contacts: int


class CommunicationStatSchema(BaseModel):
    statistic_id: int
    period_type: str
    period_start: date
    period_end: date
    total_calls: int
    total_sms: int
    unique_phones: int
    avg_call_duration_seconds: Decimal


class DashboardSummarySchema(BaseModel):
    total_cdr: int
    total_sms: int
    total_phones: int
    total_import_jobs: int
    completed_import_jobs: int
    period_days: int
    period_cdr: int
    period_sms: int
    unique_senders: int
    generated_at: datetime


class StatsRefreshRequest(BaseModel):
    mode: Literal["incremental", "full"] = "incremental"
    lookback_days: int = Field(default=7, ge=1, le=365)


class StatsRefreshResponse(BaseModel):
    tenant_id: int
    mode: str
    lookback_days: int
    celery_task_id: str


@router.get("/statistics/phones/daily", response_model=ApiResponse[list[PhoneDailyStatSchema]])
async def phone_daily_statistics(
    claims: RequireAnalyticsRead,
    repo: AsyncStatisticsRepository = Depends(get_statistics_repository),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    phone_id: int | None = None,
) -> ApiResponse[list[PhoneDailyStatSchema]]:
    """Phone daily materialized statistics."""
    result = await repo.phone_daily(
        claims.tenant_id,
        PageRequest(page=page, page_size=page_size),
        phone_id=phone_id,
    )
    return ApiResponse(
        data=[PhoneDailyStatSchema.model_validate(item.__dict__) for item in result.items],
        meta=PaginationMeta(page=result.page, page_size=result.page_size, total=result.total),
    )


@router.get("/statistics/communication", response_model=ApiResponse[list[CommunicationStatSchema]])
async def communication_statistics(
    claims: RequireAnalyticsRead,
    repo: AsyncStatisticsRepository = Depends(get_statistics_repository),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
) -> ApiResponse[list[CommunicationStatSchema]]:
    """Tenant communication aggregates."""
    result = await repo.communication(claims.tenant_id, PageRequest(page=page, page_size=page_size))
    return ApiResponse(
        data=[CommunicationStatSchema.model_validate(item.__dict__) for item in result.items],
        meta=PaginationMeta(page=result.page, page_size=result.page_size, total=result.total),
    )


@router.get("/dashboard/summary", response_model=ApiResponse[DashboardSummarySchema])
async def dashboard_summary(
    claims: RequireAnalyticsRead,
    repo: AsyncDashboardRepository = Depends(get_dashboard_repository),
    period_days: int = Query(default=30, ge=1, le=365),
) -> ApiResponse[DashboardSummarySchema]:
    """Executive dashboard KPI summary."""
    summary = await repo.get_summary(claims.tenant_id, period_days=period_days)
    return ApiResponse(data=DashboardSummarySchema.model_validate(summary.__dict__))


@router.post("/statistics/refresh", response_model=ApiResponse[StatsRefreshResponse])
async def refresh_materialized_statistics(
    body: StatsRefreshRequest,
    claims: RequireAnalyticsRefresh,
) -> ApiResponse[StatsRefreshResponse]:
    """Enqueue Celery job to rebuild materialized statistics."""
    task_id = CeleryStatsRefreshDispatcher().enqueue(
        claims.tenant_id,
        mode=body.mode,
        lookback_days=body.lookback_days,
    )
    return ApiResponse(
        data=StatsRefreshResponse(
            tenant_id=claims.tenant_id,
            mode=body.mode,
            lookback_days=body.lookback_days,
            celery_task_id=task_id,
        )
    )
