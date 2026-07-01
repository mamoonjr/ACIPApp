"""Import job ORM models for ETL tracking."""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from acip.shared_kernel.infrastructure.database.base import Base
from acip.shared_kernel.infrastructure.database.naming import fk, tenant_fk


class ImportJobModel(Base):
    """ETL import job metadata and statistics."""

    __tablename__ = "ImportJobs"

    import_job_id: Mapped[int] = mapped_column(
        "ImportJobId", BigInteger, primary_key=True, autoincrement=True
    )
    tenant_id: Mapped[int] = tenant_fk()
    job_name: Mapped[str] = mapped_column("JobName", String(200), nullable=False)
    record_type: Mapped[str] = mapped_column("RecordType", String(10), nullable=False)
    source_type: Mapped[str] = mapped_column("SourceType", String(30), nullable=False)
    source_location: Mapped[str | None] = mapped_column("SourceLocation", String(1000), nullable=True)
    plugin_id: Mapped[str] = mapped_column("PluginId", String(100), nullable=False)
    status: Mapped[str] = mapped_column("Status", String(20), nullable=False, index=True)
    total_records: Mapped[int] = mapped_column("TotalRecords", BigInteger, nullable=False, default=0)
    success_count: Mapped[int] = mapped_column("SuccessCount", BigInteger, nullable=False, default=0)
    failed_count: Mapped[int] = mapped_column("FailedCount", BigInteger, nullable=False, default=0)
    skipped_count: Mapped[int] = mapped_column("SkippedCount", BigInteger, nullable=False, default=0)
    started_at: Mapped[datetime | None] = mapped_column("StartedAt", DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(
        "CompletedAt", DateTime(timezone=True), nullable=True
    )
    created_by_user_id: Mapped[int | None] = mapped_column(
        "CreatedByUserId", Integer, ForeignKey(fk("Users", "UserId")), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class ImportErrorModel(Base):
    """Failed import records for retry and data quality reporting."""

    __tablename__ = "ImportErrors"

    import_error_id: Mapped[int] = mapped_column(
        "ImportErrorId", BigInteger, primary_key=True, autoincrement=True
    )
    import_job_id: Mapped[int] = mapped_column(
        "ImportJobId",
        BigInteger,
        ForeignKey(fk("ImportJobs", "ImportJobId")),
        nullable=False,
        index=True,
    )
    row_number: Mapped[int | None] = mapped_column("RowNumber", BigInteger, nullable=True)
    external_id: Mapped[str | None] = mapped_column("ExternalId", String(200), nullable=True)
    raw_payload: Mapped[str | None] = mapped_column("RawPayload", Text, nullable=True)
    error_code: Mapped[str] = mapped_column("ErrorCode", String(50), nullable=False)
    error_message: Mapped[str] = mapped_column("ErrorMessage", String(2000), nullable=False)
    retry_count: Mapped[int] = mapped_column("RetryCount", Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column("MaxRetries", Integer, nullable=False, default=3)
    next_retry_at: Mapped[datetime | None] = mapped_column(
        "NextRetryAt", DateTime(timezone=True), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        "ResolvedAt", DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )
