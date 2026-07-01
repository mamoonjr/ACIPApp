"""Import SMS/CDR rows from user Excel samples into SQL Server.

Expected columns:
  SMS: Sender, Receiver, MessageText, SentAt
  CDR: Caller, Receiver, StartTime, DurationSeconds, CallType

Run inside the API container:
    python scripts/import_excel_samples.py \\
        /tmp/sms_sample_arabic.xlsx /tmp/cdr_sample.xlsx
"""

from __future__ import annotations

import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from acip.config.settings import get_settings
from acip.modules.etl.domain.entities.import_job import ImportJob
from acip.modules.etl.domain.enums.import_status import ImportStatus
from acip.modules.etl.domain.enums.record_type import RecordType
from acip.modules.etl.domain.enums.source_type import SourceType
from acip.modules.etl.infrastructure.factory import build_etl_pipeline
from acip.modules.etl.infrastructure.persistence.import_job_repository import SqlAlchemyImportJobRepository
from acip.shared_kernel.infrastructure.database.session import create_db_engine, create_session_factory

TENANT_ID = 1
DEFAULT_REGION = "JO"
BATCH_SIZE = 200

_CALL_DIRECTION_MAP = {
    "INCOMING": "INBOUND",
    "INBOUND": "INBOUND",
    "OUTGOING": "OUTBOUND",
    "OUTBOUND": "OUTBOUND",
}


def _fix_jordan_phone(raw: str) -> str:
    """Pad short Jordan mobile numbers so phonenumbers can parse them."""
    cleaned = str(raw).strip()
    digits = re.sub(r"\D", "", cleaned)
    if digits.startswith("962"):
        national = digits[3:]
    elif digits.startswith("0"):
        national = digits[1:]
    else:
        national = digits
    if national.startswith("7") and len(national) < 9:
        national = national.ljust(9, "0")
    if national.startswith("7"):
        return f"+962{national}"
    return cleaned if cleaned.startswith("+") else f"+{digits}"


def _read_sheet_rows(path: Path) -> list[dict[str, Any]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    sheet = workbook.active
    rows_iter = sheet.iter_rows(values_only=True)
    header = [str(cell).strip() if cell is not None else "" for cell in next(rows_iter)]
    records: list[dict[str, Any]] = []
    for values in rows_iter:
        if not any(values):
            continue
        row = {
            header[index]: values[index]
            for index in range(len(header))
            if header[index]
        }
        records.append(row)
    workbook.close()
    return records


def _map_sms_row(row: dict[str, Any], index: int) -> dict[str, Any]:
    sender = _fix_jordan_phone(row.get("Sender", ""))
    recipient = _fix_jordan_phone(row.get("Receiver", ""))
    sent = row.get("SentAt")
    if isinstance(sent, datetime):
        sent_str = sent.strftime("%Y-%m-%d %H:%M:%S")
    else:
        sent_str = str(sent).strip()
    return {
        "sender_number": sender,
        "recipient_number": recipient,
        "sent_date_time": sent_str,
        "message_body": str(row.get("MessageText", "") or ""),
        "message_direction": "OUTBOUND",
        "external_id": f"sms-xlsx-{index:05d}",
    }


def _map_cdr_row(row: dict[str, Any], index: int) -> dict[str, Any]:
    caller = _fix_jordan_phone(row.get("Caller", ""))
    receiver = _fix_jordan_phone(row.get("Receiver", ""))
    start = row.get("StartTime")
    if isinstance(start, datetime):
        start_str = start.strftime("%Y-%m-%d %H:%M:%S")
    else:
        start_str = str(start).strip()
    call_type = str(row.get("CallType", "UNKNOWN")).strip().upper()
    duration = row.get("DurationSeconds", 0)
    try:
        duration_seconds = int(duration or 0)
    except (TypeError, ValueError):
        duration_seconds = 0
    return {
        "call_id": f"cdr-xlsx-{index:05d}",
        "caller_number": caller,
        "receiver_number": receiver,
        "start_time": start_str,
        "duration_seconds": duration_seconds,
        "call_direction": _CALL_DIRECTION_MAP.get(call_type, call_type),
        "call_type": call_type,
    }


def _import_rows(
    session,
    pipeline,
    job_repo: SqlAlchemyImportJobRepository,
    *,
    job_name: str,
    record_type: RecordType,
    plugin_id: str,
    source_path: Path,
    rows: list[dict[str, Any]],
) -> ImportJob:
    job = ImportJob(
        tenant_id=TENANT_ID,
        job_name=job_name,
        record_type=record_type,
        source_type=SourceType.EXCEL,
        plugin_id=plugin_id,
        source_location=str(source_path),
        status=ImportStatus.PENDING,
    )
    job = job_repo.add(job)
    job.mark_running(datetime.now(UTC))
    job_repo.update(job)

    offset = 0
    for batch_start in range(0, len(rows), BATCH_SIZE):
        batch = rows[batch_start : batch_start + BATCH_SIZE]
        result = pipeline._process_batch(job, batch, offset)  # noqa: SLF001
        job.total_records += result.processed
        job.success_count += result.success
        job.failed_count += result.failed
        job.skipped_count += result.skipped
        offset += len(batch)
        job_repo.update(job)

    job.mark_completed(datetime.now(UTC))
    job_repo.update(job)
    return job


def import_excel_files(sms_path: Path, cdr_path: Path) -> None:
    sms_rows = [_map_sms_row(row, index) for index, row in enumerate(_read_sheet_rows(sms_path), start=1)]
    cdr_rows = [_map_cdr_row(row, index) for index, row in enumerate(_read_sheet_rows(cdr_path), start=1)]

    settings = get_settings()
    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    session = session_factory()

    try:
        pipeline = build_etl_pipeline(session, settings)
        job_repo = SqlAlchemyImportJobRepository(session)

        sms_job = _import_rows(
            session,
            pipeline,
            job_repo,
            job_name="SMS Arabic sample import",
            record_type=RecordType.SMS,
            plugin_id="excel.sms",
            source_path=sms_path,
            rows=sms_rows,
        )
        cdr_job = _import_rows(
            session,
            pipeline,
            job_repo,
            job_name="CDR sample import",
            record_type=RecordType.CDR,
            plugin_id="excel.cdr",
            source_path=cdr_path,
            rows=cdr_rows,
        )
        session.commit()
        print(
            f"Imported SMS job #{sms_job.import_job_id}: "
            f"{sms_job.success_count} ok, {sms_job.failed_count} failed, {sms_job.skipped_count} skipped "
            f"(of {sms_job.total_records})"
        )
        print(
            f"Imported CDR job #{cdr_job.import_job_id}: "
            f"{cdr_job.success_count} ok, {cdr_job.failed_count} failed, {cdr_job.skipped_count} skipped "
            f"(of {cdr_job.total_records})"
        )
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        engine.dispose()


if __name__ == "__main__":
    sms_file = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/sms_sample_arabic.xlsx")
    cdr_file = Path(sys.argv[2] if len(sys.argv) > 2 else "/tmp/cdr_sample.xlsx")
    if not sms_file.is_file():
        raise SystemExit(f"SMS file not found: {sms_file}")
    if not cdr_file.is_file():
        raise SystemExit(f"CDR file not found: {cdr_file}")
    import_excel_files(sms_file, cdr_file)
