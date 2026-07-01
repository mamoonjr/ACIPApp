"""Reports API routes."""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from acip.modules.identity.domain.services.interfaces import AccessTokenClaims
from acip.modules.identity.presentation.permissions import require_permission
from acip.modules.reports.application.services.report_service import ReportService
from acip.presentation.api.dependencies.async_db import get_report_service
from acip.presentation.responses import ApiResponse

router = APIRouter(prefix="/reports", tags=["Reports"])

RequireReportsRead = Annotated[AccessTokenClaims, Depends(require_permission("reports.read"))]
RequireReportsExport = Annotated[AccessTokenClaims, Depends(require_permission("reports.export"))]


class TenantOverviewReportSchema(BaseModel):
    tenant_id: int
    report_type: str
    generated_at: datetime
    summary: dict[str, Any]


@router.get("/tenant-overview", response_model=ApiResponse[TenantOverviewReportSchema])
async def tenant_overview_report(
    claims: RequireReportsRead,
    service: ReportService = Depends(get_report_service),
) -> ApiResponse[TenantOverviewReportSchema]:
    """Generate tenant communication overview report."""
    report = await service.tenant_overview(claims.tenant_id)
    return ApiResponse(data=TenantOverviewReportSchema.model_validate(report.__dict__))


@router.get("/tenant-overview/export", response_model=ApiResponse[dict[str, Any]])
async def export_tenant_overview(
    claims: RequireReportsExport,
    service: ReportService = Depends(get_report_service),
) -> ApiResponse[dict[str, Any]]:
    """Export tenant overview report as JSON payload."""
    report = await service.tenant_overview(claims.tenant_id)
    return ApiResponse(data=report.to_dict())
