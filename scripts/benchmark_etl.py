#!/usr/bin/env python3
"""ACIP ETL load benchmark — measures million-record ingestion throughput.

Examples:
    python scripts/benchmark_etl.py --records 1000000 --record-type CDR
    python scripts/benchmark_etl.py --records 50000 --record-type SMS --batch-size 10000
    python scripts/benchmark_etl.py --records 100000 --record-type CDR --output-dir ./benchmark-data

Prerequisites:
    - SQL Server running with schema migrated (`alembic upgrade head`)
    - Integration tenant will be created automatically (TenantId=9999)
    - Sufficient disk space for generated CSV (~150MB per 1M CDR rows)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running without editable install from repo root
_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "src"))

from acip.config.settings import get_settings
from acip.modules.etl.benchmark.runner import run_etl_benchmark
from acip.modules.etl.domain.enums.record_type import RecordType
from acip.shared_kernel.infrastructure.database.session import (
    check_database_connection,
    create_db_engine,
    create_session_factory,
    session_scope,
)
from acip.modules.etl.benchmark.db_helpers import (
    BENCHMARK_TENANT_ID,
    cleanup_tenant_etl_data,
    ensure_benchmark_tenant,
)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ACIP ETL load benchmark")
    parser.add_argument(
        "--records",
        type=int,
        default=1_000_000,
        help="Number of records to generate and import (default: 1,000,000)",
    )
    parser.add_argument(
        "--record-type",
        choices=["CDR", "SMS"],
        default="CDR",
        help="Record type to benchmark (default: CDR)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=None,
        help="ETL batch size override (default: ETL_BATCH_SIZE from settings)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("benchmark-data"),
        help="Directory for generated CSV files (default: ./benchmark-data)",
    )
    parser.add_argument(
        "--tenant-id",
        type=int,
        default=BENCHMARK_TENANT_ID,
        help=f"Tenant id for benchmark data (default: {BENCHMARK_TENANT_ID})",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON report only",
    )
    parser.add_argument(
        "--no-cleanup",
        action="store_true",
        help="Keep benchmark rows in database after run",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    settings = get_settings()
    engine = create_db_engine(settings)

    if not check_database_connection(engine):
        print("ERROR: SQL Server not reachable. Check DATABASE_URL and docker compose.", file=sys.stderr)
        return 1

    record_type = RecordType(args.record_type)
    session_factory = create_session_factory(engine)

    print(f"Starting ETL benchmark: {args.records:,} {args.record_type} records")
    print(f"Batch size: {args.batch_size or settings.etl_batch_size}")
    print(f"Output dir: {args.output_dir.resolve()}")

    with session_scope(session_factory) as session:
        ensure_benchmark_tenant(session, args.tenant_id)
        session.commit()

        result = run_etl_benchmark(
            record_type=record_type,
            record_count=args.records,
            tenant_id=args.tenant_id,
            output_dir=args.output_dir,
            batch_size=args.batch_size,
            settings=settings,
            session=session,
            job_name_prefix="benchmark",
        )

        if not args.no_cleanup:
            cleanup_tenant_etl_data(session, args.tenant_id)

    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print("\n=== ACIP ETL Benchmark Report ===")
        print(f"Record type:         {result.record_type}")
        print(f"Requested records:   {result.requested_records:,}")
        print(f"Import job id:       {result.import_job_id}")
        print(f"Status:              {result.status}")
        print(f"Success / Failed / Skipped: {result.success_count:,} / {result.failed_count:,} / {result.skipped_count:,}")
        print(f"DB row count:        {result.db_row_count:,}")
        print(f"Batch size:          {result.batch_size:,}")
        print(f"Duration:            {result.duration_seconds:.3f}s")
        print(f"Throughput:          {result.records_per_second:,.2f} records/sec")
        print(f"CSV path:            {result.csv_path}")
        print(f"Started:             {result.started_at.isoformat()}")
        print(f"Completed:           {result.completed_at.isoformat()}")

    return 0 if result.status == "COMPLETED" and result.success_count == args.records else 1


if __name__ == "__main__":
    raise SystemExit(main())
