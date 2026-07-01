"""Report generation service."""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from acip.modules.analytics.infrastructure.persistence.analytics_repositories import AsyncDashboardRepository


@dataclass(frozen=True)
class TenantOverviewReport:
    """Tenant communication overview report."""

    tenant_id: int
    report_type: str
    generated_at: datetime
    summary: dict[str, int | str]

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["generated_at"] = self.generated_at.isoformat()
        return data


class ReportService:
    """Generate exportable tenant reports."""

    def __init__(self, session: AsyncSession) -> None:
        self._dashboard = AsyncDashboardRepository(session)

    async def tenant_overview(self, tenant_id: int) -> TenantOverviewReport:
        summary = await self._dashboard.get_summary(tenant_id)
        return TenantOverviewReport(
            tenant_id=tenant_id,
            report_type="tenant_overview",
            generated_at=datetime.now(UTC),
            summary={
                "total_cdr": summary.total_cdr,
                "total_sms": summary.total_sms,
                "total_phones": summary.total_phones,
                "total_import_jobs": summary.total_import_jobs,
                "completed_import_jobs": summary.completed_import_jobs,
            },
        )
