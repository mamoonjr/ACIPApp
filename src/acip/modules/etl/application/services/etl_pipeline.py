"""ETL pipeline orchestrator — validate, normalize, deduplicate, load."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any

from acip.modules.etl.application.dtos.import_dtos import BatchResult
from acip.modules.etl.application.ports.load_ports import ICdrBulkLoader, IPhoneResolver, ISmsBulkLoader
from acip.modules.etl.domain.entities.import_error import ImportError
from acip.modules.etl.domain.entities.import_job import ImportJob
from acip.modules.etl.domain.enums.record_type import RecordType
from acip.modules.etl.domain.plugins.interfaces import IPluginRegistry, ImportSource
from acip.modules.etl.domain.services.interfaces import (
    IImportErrorRepository,
    IImportJobRepository,
    IPhoneNormalizationService,
    IRecordHashService,
    IRecordValidator,
)
from acip.modules.etl.domain.value_objects.staging_records import RawCdrRecord, RawSmsRecord
from acip.shared_kernel.infrastructure.logging import get_logger

logger = get_logger(__name__)


class EtlPipeline:
    """Processes import jobs in batches for million-record scale."""

    def __init__(
        self,
        job_repository: IImportJobRepository,
        error_repository: IImportErrorRepository,
        plugin_registry: IPluginRegistry,
        phone_normalizer: IPhoneNormalizationService,
        hash_service: IRecordHashService,
        cdr_validator: IRecordValidator,
        sms_validator: IRecordValidator,
        cdr_loader: ICdrBulkLoader,
        sms_loader: ISmsBulkLoader,
        phone_resolver: IPhoneResolver,
        batch_size: int,
        default_region: str,
        source_system: str,
    ) -> None:
        self._jobs = job_repository
        self._errors = error_repository
        self._plugins = plugin_registry
        self._phone_normalizer = phone_normalizer
        self._hash_service = hash_service
        self._cdr_validator = cdr_validator
        self._sms_validator = sms_validator
        self._cdr_loader = cdr_loader
        self._sms_loader = sms_loader
        self._phone_resolver = phone_resolver
        self._batch_size = batch_size
        self._default_region = default_region
        self._source_system = source_system

    def run(self, job: ImportJob, source_options: dict[str, str]) -> ImportJob:
        """Execute full ETL pipeline for an import job."""
        job.mark_running(datetime.now(UTC))
        self._jobs.update(job)

        plugin = self._plugins.get(job.plugin_id)
        source = ImportSource(location=job.source_location or "", options=source_options)
        row_offset = 0

        try:
            for batch in plugin.extract_batches(source, self._batch_size):
                result = self._process_batch(job, batch, row_offset)
                job.total_records += result.processed
                job.success_count += result.success
                job.failed_count += result.failed
                job.skipped_count += result.skipped
                row_offset += len(batch)
                self._jobs.update(job)

            job.mark_completed(datetime.now(UTC))
        except Exception as exc:
            logger.exception("etl_job_failed", import_job_id=job.import_job_id, error=str(exc))
            job.mark_failed(datetime.now(UTC))
            raise
        finally:
            self._jobs.update(job)

        return job

    def _process_batch(
        self,
        job: ImportJob,
        rows: list[dict[str, Any]],
        row_offset: int,
    ) -> BatchResult:
        if job.record_type == RecordType.CDR:
            return self._process_cdr_batch(job, rows, row_offset)
        return self._process_sms_batch(job, rows, row_offset)

    def _process_cdr_batch(
        self,
        job: ImportJob,
        rows: list[dict[str, Any]],
        row_offset: int,
    ) -> BatchResult:
        result = BatchResult(processed=len(rows))
        staging: list[RawCdrRecord] = []
        errors: list[ImportError] = []
        batch_hashes: set[bytes] = set()

        for idx, row in enumerate(rows):
            row_number = row_offset + idx + 1
            normalized_row = {k.lower().strip(): v for k, v in row.items() if k}
            validation = self._cdr_validator.validate(normalized_row, row_number)
            if not validation.is_valid:
                result = BatchResult(
                    processed=result.processed,
                    success=result.success,
                    failed=result.failed + 1,
                    skipped=result.skipped,
                )
                errors.append(
                    self._build_error(job, row_number, validation.error_code, validation.errors[0], row)
                )
                continue

            caller = self._phone_normalizer.normalize(
                str(normalized_row["caller_number"]), self._default_region
            )
            receiver = self._phone_normalizer.normalize(
                str(normalized_row["receiver_number"]), self._default_region
            )
            if caller is None or receiver is None:
                result = BatchResult(
                    processed=result.processed,
                    success=result.success,
                    failed=result.failed + 1,
                    skipped=result.skipped,
                )
                errors.append(
                    self._build_error(
                        job, row_number, "INVALID_PHONE", "Invalid phone number", row
                    )
                )
                continue

            start_time = self._parse_datetime(str(normalized_row["start_time"]))
            duration_seconds = int(normalized_row.get("duration_seconds") or 0)
            end_time = None
            if duration_seconds > 0:
                end_time = start_time + timedelta(seconds=duration_seconds)
            record_hash = self._hash_service.hash_cdr(
                job.tenant_id,
                self._source_system,
                str(normalized_row["call_id"]),
                start_time.isoformat(),
            )

            if record_hash in batch_hashes:
                result = BatchResult(
                    processed=result.processed,
                    success=result.success,
                    failed=result.failed,
                    skipped=result.skipped + 1,
                )
                continue
            batch_hashes.add(record_hash)

            caller_id = self._phone_resolver.resolve(
                job.tenant_id,
                caller.original_number,
                caller.normalized_number,
                caller.international_format,
            )
            receiver_id = self._phone_resolver.resolve(
                job.tenant_id,
                receiver.original_number,
                receiver.normalized_number,
                receiver.international_format,
            )

            staging.append(
                RawCdrRecord(
                    tenant_id=job.tenant_id,
                    call_id=str(normalized_row["call_id"]),
                    source_system=self._source_system,
                    caller_number=caller.original_number,
                    receiver_number=receiver.original_number,
                    caller_phone_id=caller_id,
                    receiver_phone_id=receiver_id,
                    start_time=start_time,
                    end_time=end_time,
                    duration_seconds=duration_seconds,
                    record_hash=record_hash,
                    import_batch_id=job.import_job_id,
                    call_direction=str(normalized_row.get("call_direction", "UNKNOWN")),
                )
            )

        existing = self._cdr_loader.existing_hashes(
            job.tenant_id, {r.record_hash for r in staging}
        )
        to_load = [r for r in staging if r.record_hash not in existing]
        skipped_dup = len(staging) - len(to_load)

        if to_load:
            loaded = self._cdr_loader.load(to_load)
            result = BatchResult(
                processed=result.processed,
                success=result.success + loaded,
                failed=result.failed,
                skipped=result.skipped + skipped_dup,
            )
        else:
            result = BatchResult(
                processed=result.processed,
                success=result.success,
                failed=result.failed,
                skipped=result.skipped + skipped_dup,
            )

        if errors:
            self._errors.add_many(errors)

        return result

    def _process_sms_batch(
        self,
        job: ImportJob,
        rows: list[dict[str, Any]],
        row_offset: int,
    ) -> BatchResult:
        result = BatchResult(processed=len(rows))
        staging: list[RawSmsRecord] = []
        errors: list[ImportError] = []
        batch_hashes: set[bytes] = set()

        for idx, row in enumerate(rows):
            row_number = row_offset + idx + 1
            normalized_row = {k.lower().strip(): v for k, v in row.items() if k}
            validation = self._sms_validator.validate(normalized_row, row_number)
            if not validation.is_valid:
                result = BatchResult(
                    processed=result.processed,
                    success=result.success,
                    failed=result.failed + 1,
                    skipped=result.skipped,
                )
                errors.append(
                    self._build_error(job, row_number, validation.error_code, validation.errors[0], row)
                )
                continue

            sender = self._phone_normalizer.normalize(
                str(normalized_row["sender_number"]), self._default_region
            )
            recipient = self._phone_normalizer.normalize(
                str(normalized_row["recipient_number"]), self._default_region
            )
            if sender is None or recipient is None:
                result = BatchResult(
                    processed=result.processed,
                    success=result.success,
                    failed=result.failed + 1,
                    skipped=result.skipped,
                )
                errors.append(
                    self._build_error(
                        job, row_number, "INVALID_PHONE", "Invalid phone number", row
                    )
                )
                continue

            sent_time = self._parse_datetime(str(normalized_row["sent_date_time"]))
            body = str(normalized_row.get("message_body", "") or "")
            body_hash = self._hash_service.hash_text(body)
            record_hash = self._hash_service.hash_sms(
                job.tenant_id,
                self._source_system,
                sender.international_format,
                recipient.international_format,
                sent_time.isoformat(),
                body_hash,
            )

            if record_hash in batch_hashes:
                result = BatchResult(
                    processed=result.processed,
                    success=result.success,
                    failed=result.failed,
                    skipped=result.skipped + 1,
                )
                continue
            batch_hashes.add(record_hash)

            sender_id = self._phone_resolver.resolve(
                job.tenant_id,
                sender.original_number,
                sender.normalized_number,
                sender.international_format,
            )
            recipient_id = self._phone_resolver.resolve(
                job.tenant_id,
                recipient.original_number,
                recipient.normalized_number,
                recipient.international_format,
            )

            staging.append(
                RawSmsRecord(
                    tenant_id=job.tenant_id,
                    source_system=self._source_system,
                    sender_number=sender.original_number,
                    recipient_number=recipient.original_number,
                    sender_phone_id=sender_id,
                    recipient_phone_id=recipient_id,
                    sent_date_time=sent_time,
                    body_hash=body_hash,
                    record_hash=record_hash,
                    message_body=body or None,
                    character_count=len(body),
                    import_batch_id=job.import_job_id,
                    message_direction=str(normalized_row.get("message_direction", "UNKNOWN")),
                    conversation_id=normalized_row.get("conversation_id"),
                )
            )

        existing = self._sms_loader.existing_hashes(
            job.tenant_id, {r.record_hash for r in staging}
        )
        to_load = [r for r in staging if r.record_hash not in existing]
        skipped_dup = len(staging) - len(to_load)

        if to_load:
            loaded = self._sms_loader.load(to_load)
            result = BatchResult(
                processed=result.processed,
                success=result.success + loaded,
                failed=result.failed,
                skipped=result.skipped + skipped_dup,
            )
        else:
            result = BatchResult(
                processed=result.processed,
                success=result.success,
                failed=result.failed,
                skipped=result.skipped + skipped_dup,
            )

        if errors:
            self._errors.add_many(errors)

        return result

    def _build_error(
        self,
        job: ImportJob,
        row_number: int,
        code: str,
        message: str,
        row: dict[str, Any],
    ) -> ImportError:
        return ImportError(
            import_job_id=job.import_job_id or 0,
            row_number=row_number,
            error_code=code,
            error_message=message[:2000],
            raw_payload=json.dumps(row, default=str)[:8000],
            max_retries=3,
        )

    def _parse_datetime(self, value: str) -> datetime:
        for fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S.%f",
        ):
            try:
                return datetime.strptime(value[:26], fmt)
            except ValueError:
                continue
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
