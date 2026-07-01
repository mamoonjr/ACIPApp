"""ETL benchmark runner — measures throughput for large imports."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from acip.config.settings import Settings, get_settings
from acip.modules.etl.benchmark.csv_generator import CdrCsvGenerator, SmsCsvGenerator
from acip.modules.etl.domain.entities.import_job import ImportJob
from acip.modules.etl.domain.enums.import_status import ImportStatus
from acip.modules.etl.domain.enums.record_type import RecordType
from acip.modules.etl.domain.enums.source_type import SourceType
from acip.modules.etl.infrastructure.factory import build_etl_pipeline
from acip.modules.etl.infrastructure.persistence.import_job_repository import (
    SqlAlchemyImportJobRepository,
)
from acip.shared_kernel.infrastructure.database.models.cdr import CdrModel
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel
from acip.shared_kernel.infrastructure.database.session import (
    create_db_engine,
    create_session_factory,
)


@dataclass(frozen=True)
class BenchmarkResult:
    """Throughput metrics from an ETL benchmark run."""

    record_type: str
    requested_records: int
    import_job_id: int
    status: str
    total_records: int
    success_count: int
    failed_count: int
    skipped_count: int
    db_row_count: int
    batch_size: int
    duration_seconds: float
    records_per_second: float
    csv_path: str
    started_at: datetime
    completed_at: datetime

    def to_dict(self) -> dict[str, object]:
        """Serialize for JSON output."""
        data = asdict(self)
        data["started_at"] = self.started_at.isoformat()
        data["completed_at"] = self.completed_at.isoformat()
        return data


def run_etl_benchmark(
    *,
    record_type: RecordType,
    record_count: int,
    tenant_id: int,
    output_dir: Path,
    batch_size: int | None = None,
    settings: Settings | None = None,
    session: Session | None = None,
    job_name_prefix: str = "benchmark",
) -> BenchmarkResult:
    """Generate CSV, run ETL pipeline, and return throughput metrics."""
    if record_count < 1:
        raise ValueError("record_count must be >= 1")

    app_settings = settings or get_settings()
    if batch_size is not None:
        app_settings = app_settings.model_copy(update={"etl_batch_size": batch_size})
    effective_batch = app_settings.etl_batch_size
    owns_session = session is None

    if owns_session:
        engine = create_db_engine(app_settings)
        session_factory = create_session_factory(engine)
        session = session_factory()

    assert session is not None

    output_dir.mkdir(parents=True, exist_ok=True)
    if record_type == RecordType.CDR:
        csv_path = output_dir / f"benchmark_cdr_{record_count}.csv"
        CdrCsvGenerator().write_file(csv_path, record_count)
        plugin_id = "csv.cdr"
    else:
        csv_path = output_dir / f"benchmark_sms_{record_count}.csv"
        SmsCsvGenerator().write_file(csv_path, record_count)
        plugin_id = "csv.sms"

    job_repo = SqlAlchemyImportJobRepository(session)
    job = job_repo.add(
        ImportJob(
            tenant_id=tenant_id,
            job_name=f"{job_name_prefix}-{record_type.value.lower()}-{record_count}",
            record_type=record_type,
            source_type=SourceType.CSV,
            plugin_id=plugin_id,
            source_location=str(csv_path),
            status=ImportStatus.PENDING,
        )
    )
    session.commit()

    pipeline = build_etl_pipeline(session, app_settings)

    started_at = datetime.now(UTC)
    t0 = time.perf_counter()
    completed_job = pipeline.run(job, {})
    duration = time.perf_counter() - t0
    completed_at = datetime.now(UTC)
    session.commit()

    if record_type == RecordType.CDR:
        db_count = session.scalar(
            select(func.count())
            .select_from(CdrModel)
            .where(
                CdrModel.tenant_id == tenant_id,
                CdrModel.import_batch_id == job.import_job_id,
            )
        )
    else:
        db_count = session.scalar(
            select(func.count())
            .select_from(SmsModel)
            .where(
                SmsModel.tenant_id == tenant_id,
                SmsModel.import_batch_id == job.import_job_id,
            )
        )

    db_count = int(db_count or 0)
    rps = completed_job.success_count / duration if duration > 0 else 0.0

    result = BenchmarkResult(
        record_type=record_type.value,
        requested_records=record_count,
        import_job_id=job.import_job_id or 0,
        status=completed_job.status.value,
        total_records=completed_job.total_records,
        success_count=completed_job.success_count,
        failed_count=completed_job.failed_count,
        skipped_count=completed_job.skipped_count,
        db_row_count=db_count,
        batch_size=effective_batch,
        duration_seconds=round(duration, 3),
        records_per_second=round(rps, 2),
        csv_path=str(csv_path),
        started_at=started_at,
        completed_at=completed_at,
    )

    if owns_session:
        session.close()

    return result
