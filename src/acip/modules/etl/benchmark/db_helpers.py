"""Database helpers for ETL benchmarks and integration tests."""

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from acip.shared_kernel.infrastructure.database.models.cdr import CdrModel
from acip.shared_kernel.infrastructure.database.models.import_job import ImportErrorModel, ImportJobModel
from acip.shared_kernel.infrastructure.database.models.phone import PhoneModel
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel
from acip.shared_kernel.infrastructure.database.models.tenant import TenantModel

BENCHMARK_TENANT_ID = 9999


def ensure_benchmark_tenant(session: Session, tenant_id: int = BENCHMARK_TENANT_ID) -> int:
    """Create benchmark tenant if missing."""
    tenant = session.get(TenantModel, tenant_id)
    if tenant is None:
        session.add(
            TenantModel(
                tenant_id=tenant_id,
                tenant_code="BENCHMARK",
                tenant_name="ETL Benchmark Tenant",
                data_retention_days=30,
            )
        )
        session.flush()
    return tenant_id


def cleanup_tenant_etl_data(session: Session, tenant_id: int = BENCHMARK_TENANT_ID) -> None:
    """Remove ETL artifacts for a tenant (order respects foreign keys)."""
    job_ids = list(
        session.scalars(select(ImportJobModel.import_job_id).where(ImportJobModel.tenant_id == tenant_id)).all()
    )
    if job_ids:
        session.execute(delete(ImportErrorModel).where(ImportErrorModel.import_job_id.in_(job_ids)))
    session.execute(delete(CdrModel).where(CdrModel.tenant_id == tenant_id))
    session.execute(delete(SmsModel).where(SmsModel.tenant_id == tenant_id))
    session.execute(delete(ImportJobModel).where(ImportJobModel.tenant_id == tenant_id))
    session.execute(delete(PhoneModel).where(PhoneModel.tenant_id == tenant_id))
    session.flush()


def count_cdr_for_tenant(session: Session, tenant_id: int) -> int:
    """Return CDR row count for tenant."""
    return int(session.scalar(select(func.count()).select_from(CdrModel).where(CdrModel.tenant_id == tenant_id)) or 0)


def count_sms_for_tenant(session: Session, tenant_id: int) -> int:
    """Return SMS row count for tenant."""
    return int(session.scalar(select(func.count()).select_from(SmsModel).where(SmsModel.tenant_id == tenant_id)) or 0)


def count_import_errors(session: Session, import_job_id: int) -> int:
    """Return error count for an import job."""
    return int(
        session.scalar(
            select(func.count())
            .select_from(ImportErrorModel)
            .where(ImportErrorModel.import_job_id == import_job_id)
        )
        or 0
    )
