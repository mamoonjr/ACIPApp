"""CDR Analytics Engine API routes."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from acip.modules.analytics.application.dtos.cdr_analytics_dtos import CdrAnalyticsQuery
from acip.modules.analytics.application.services.cdr_analytics_engine import CdrAnalyticsEngine
from acip.modules.analytics.application.dtos.cdr_analytics_dtos import CdrAnalyticsReport
from acip.modules.analytics.presentation.schemas.cdr_analytics_schemas import (
    CdrAnalyticsReportSchema,
    CdrCallSummarySchema,
    CommunicationPatternSchema,
    DailyActivitySchema,
    HourlyActivitySchema,
    MonthlyTrendSchema,
    TopContactSchema,
)
from acip.modules.identity.domain.services.interfaces import AccessTokenClaims
from acip.modules.identity.presentation.permissions import require_permission
from acip.presentation.api.dependencies.async_db import get_cdr_analytics_engine
from acip.presentation.responses import ApiResponse

router = APIRouter(prefix="/cdr/analytics", tags=["CDR Analytics"])

RequireCdrAnalytics = Annotated[AccessTokenClaims, Depends(require_permission("analytics.read"))]


def _build_query(
    claims: AccessTokenClaims,
    phone_id: int | None,
    from_date: date | None,
    to_date: date | None,
    top_contacts_limit: int,
) -> CdrAnalyticsQuery:
    return CdrAnalyticsQuery(
        tenant_id=claims.tenant_id,
        phone_id=phone_id,
        from_date=from_date,
        to_date=to_date,
        top_contacts_limit=top_contacts_limit,
    )


def _report_to_schema(report: CdrAnalyticsReport) -> CdrAnalyticsReportSchema:
    return CdrAnalyticsReportSchema(
        tenant_id=report.tenant_id,
        phone_id=report.phone_id,
        from_date=report.from_date,
        to_date=report.to_date,
        summary=CdrCallSummarySchema.model_validate(report.summary.__dict__),
        top_contacts=[TopContactSchema.model_validate(c.__dict__) for c in report.top_contacts],
        hourly_activity=[HourlyActivitySchema.model_validate(h.__dict__) for h in report.hourly_activity],
        daily_activity=[DailyActivitySchema.model_validate(d.__dict__) for d in report.daily_activity],
        monthly_trends=[MonthlyTrendSchema.model_validate(m.__dict__) for m in report.monthly_trends],
        communication_pattern=CommunicationPatternSchema.model_validate(
            report.communication_pattern.__dict__
        ),
        generated_at=report.generated_at,
        cache_hit=report.cache_hit,
    )


@router.get("/report", response_model=ApiResponse[CdrAnalyticsReportSchema])
async def cdr_analytics_report(
    claims: RequireCdrAnalytics,
    engine: CdrAnalyticsEngine = Depends(get_cdr_analytics_engine),
    phone_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    top_contacts_limit: int = Query(default=10, ge=1, le=100),
    use_cache: bool = Query(default=True),
) -> ApiResponse[CdrAnalyticsReportSchema]:
    """Full CDR analytics report for tenant or a specific phone."""
    query = _build_query(claims, phone_id, from_date, to_date, top_contacts_limit)
    report = await engine.build_report(query, use_cache=use_cache)
    return ApiResponse(data=_report_to_schema(report))


@router.get("/summary", response_model=ApiResponse[CdrCallSummarySchema])
async def cdr_call_summary(
    claims: RequireCdrAnalytics,
    engine: CdrAnalyticsEngine = Depends(get_cdr_analytics_engine),
    phone_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> ApiResponse[CdrCallSummarySchema]:
    """Total calls, direction split, average duration, frequency, active days."""
    query = _build_query(claims, phone_id, from_date, to_date, top_contacts_limit=10)
    summary = await engine.get_call_summary(query)
    return ApiResponse(data=CdrCallSummarySchema.model_validate(summary.__dict__))


@router.get("/contacts/top", response_model=ApiResponse[list[TopContactSchema]])
async def cdr_top_contacts(
    claims: RequireCdrAnalytics,
    engine: CdrAnalyticsEngine = Depends(get_cdr_analytics_engine),
    phone_id: int = Query(..., description="Subject phone for contact ranking"),
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = Query(default=10, ge=1, le=100),
) -> ApiResponse[list[TopContactSchema]]:
    """Top contacts by call volume with relationship scores."""
    query = _build_query(claims, phone_id, from_date, to_date, top_contacts_limit=limit)
    contacts = await engine.get_top_contacts(query)
    return ApiResponse(data=[TopContactSchema.model_validate(c.__dict__) for c in contacts])


@router.get("/activity/hourly", response_model=ApiResponse[list[HourlyActivitySchema]])
async def cdr_hourly_activity(
    claims: RequireCdrAnalytics,
    engine: CdrAnalyticsEngine = Depends(get_cdr_analytics_engine),
    phone_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> ApiResponse[list[HourlyActivitySchema]]:
    """Hourly call distribution (24 buckets)."""
    query = _build_query(claims, phone_id, from_date, to_date, top_contacts_limit=10)
    items = await engine.get_hourly_activity(query)
    return ApiResponse(data=[HourlyActivitySchema.model_validate(i.__dict__) for i in items])


@router.get("/activity/daily", response_model=ApiResponse[list[DailyActivitySchema]])
async def cdr_daily_activity(
    claims: RequireCdrAnalytics,
    engine: CdrAnalyticsEngine = Depends(get_cdr_analytics_engine),
    phone_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> ApiResponse[list[DailyActivitySchema]]:
    """Daily call activity timeline."""
    query = _build_query(claims, phone_id, from_date, to_date, top_contacts_limit=10)
    items = await engine.get_daily_activity(query)
    return ApiResponse(data=[DailyActivitySchema.model_validate(i.__dict__) for i in items])


@router.get("/trends/monthly", response_model=ApiResponse[list[MonthlyTrendSchema]])
async def cdr_monthly_trends(
    claims: RequireCdrAnalytics,
    engine: CdrAnalyticsEngine = Depends(get_cdr_analytics_engine),
    phone_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> ApiResponse[list[MonthlyTrendSchema]]:
    """Monthly CDR trends with period-over-period ratio."""
    query = _build_query(claims, phone_id, from_date, to_date, top_contacts_limit=10)
    items = await engine.get_monthly_trends(query)
    return ApiResponse(data=[MonthlyTrendSchema.model_validate(i.__dict__) for i in items])


@router.get("/pattern", response_model=ApiResponse[CommunicationPatternSchema])
async def cdr_communication_pattern(
    claims: RequireCdrAnalytics,
    engine: CdrAnalyticsEngine = Depends(get_cdr_analytics_engine),
    phone_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> ApiResponse[CommunicationPatternSchema]:
    """Derived communication behavior pattern."""
    query = _build_query(claims, phone_id, from_date, to_date, top_contacts_limit=10)
    pattern = await engine.get_communication_pattern(query)
    return ApiResponse(data=CommunicationPatternSchema.model_validate(pattern.__dict__))
