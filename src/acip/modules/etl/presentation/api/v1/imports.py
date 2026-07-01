"""Import job API routes."""

from fastapi import APIRouter, Depends, Query

from acip.modules.audit.application.services.audit_service import AuditService
from acip.modules.etl.application.dtos.import_dtos import StartImportCommand
from acip.modules.etl.application.services.data_quality_service import DataQualityReportService
from acip.modules.etl.application.services.import_service import ImportService
from acip.modules.etl.domain.entities.import_job import ImportJob
from acip.modules.etl.infrastructure.persistence.import_error_repository import (
    SqlAlchemyImportErrorRepository,
)
from acip.modules.etl.presentation.dependencies import (
    RequireImportsCreate,
    RequireImportsRead,
    get_audit_service,
    get_data_quality_service,
    get_import_error_repository,
    get_import_service,
)
from acip.modules.etl.presentation.schemas.import_schemas import (
    DataQualityReportResponse,
    ImportErrorResponse,
    ImportJobResponse,
    ImportStatsResponse,
    RetryImportRequest,
    RetryImportResponse,
    StartImportRequest,
)
from acip.presentation.responses import ApiResponse, PaginationMeta

router = APIRouter(prefix="/imports", tags=["Imports"])


def _job_response(job: ImportJob, celery_task_id: str | None = None) -> ImportJobResponse:
    return ImportJobResponse(
        import_job_id=job.import_job_id or 0,
        tenant_id=job.tenant_id,
        job_name=job.job_name,
        record_type=job.record_type.value,
        source_type=job.source_type.value,
        plugin_id=job.plugin_id,
        source_location=job.source_location,
        status=job.status.value,
        total_records=job.total_records,
        success_count=job.success_count,
        failed_count=job.failed_count,
        skipped_count=job.skipped_count,
        success_rate_percent=job.success_rate_percent,
        started_at=job.started_at,
        completed_at=job.completed_at,
        created_by_user_id=job.created_by_user_id,
        celery_task_id=celery_task_id,
    )


@router.post("", response_model=ApiResponse[ImportJobResponse])
def start_import(
    body: StartImportRequest,
    claims: RequireImportsCreate,
    import_service: ImportService = Depends(get_import_service),
    audit_service: AuditService = Depends(get_audit_service),
) -> ApiResponse[ImportJobResponse]:
    """Create and enqueue a new import job."""
    job, task_id = import_service.start_import(
        StartImportCommand(
            tenant_id=claims.tenant_id,
            job_name=body.job_name,
            record_type=body.record_type,
            source_type=body.source_type,
            plugin_id=body.plugin_id,
            source_location=body.source_location,
            source_options=body.source_options,
            created_by_user_id=claims.user_id,
        )
    )
    audit_service.log_import_start(
        tenant_id=claims.tenant_id,
        user_id=claims.user_id,
        import_job_id=job.import_job_id or 0,
        job_name=job.job_name,
    )
    return ApiResponse(data=_job_response(job, task_id))


@router.get("/{import_job_id}", response_model=ApiResponse[ImportJobResponse])
def get_import_job(
    import_job_id: int,
    claims: RequireImportsRead,
    import_service: ImportService = Depends(get_import_service),
) -> ApiResponse[ImportJobResponse]:
    """Return import job status."""
    job = import_service.get_job(import_job_id, claims.tenant_id)
    return ApiResponse(data=_job_response(job))


@router.get("/{import_job_id}/stats", response_model=ApiResponse[ImportStatsResponse])
def get_import_stats(
    import_job_id: int,
    claims: RequireImportsRead,
    import_service: ImportService = Depends(get_import_service),
) -> ApiResponse[ImportStatsResponse]:
    """Return import job counters."""
    job = import_service.get_job(import_job_id, claims.tenant_id)
    return ApiResponse(
        data=ImportStatsResponse(
            import_job_id=import_job_id,
            status=job.status.value,
            total_records=job.total_records,
            success_count=job.success_count,
            failed_count=job.failed_count,
            skipped_count=job.skipped_count,
            success_rate_percent=job.success_rate_percent,
        )
    )


@router.get("/{import_job_id}/quality-report", response_model=ApiResponse[DataQualityReportResponse])
def get_quality_report(
    import_job_id: int,
    claims: RequireImportsRead,
    import_service: ImportService = Depends(get_import_service),
    quality_service: DataQualityReportService = Depends(get_data_quality_service),
) -> ApiResponse[DataQualityReportResponse]:
    """Return data quality report for an import job."""
    import_service.get_job(import_job_id, claims.tenant_id)
    report = quality_service.build(import_job_id)
    return ApiResponse(
        data=DataQualityReportResponse(
            import_job_id=report.import_job_id,
            record_type=report.record_type,
            status=report.status,
            total_records=report.total_records,
            success_count=report.success_count,
            failed_count=report.failed_count,
            skipped_count=report.skipped_count,
            success_rate_percent=report.success_rate_percent,
            error_breakdown=report.error_breakdown,
            duration_seconds=report.duration_seconds,
            started_at=report.started_at,
            completed_at=report.completed_at,
        )
    )


@router.get("/{import_job_id}/errors", response_model=ApiResponse[list[ImportErrorResponse]])
def list_import_errors(
    import_job_id: int,
    claims: RequireImportsRead,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    import_service: ImportService = Depends(get_import_service),
    error_repo: SqlAlchemyImportErrorRepository = Depends(get_import_error_repository),
) -> ApiResponse[list[ImportErrorResponse]]:
    """Return paginated import errors."""
    import_service.get_job(import_job_id, claims.tenant_id)
    errors, total = error_repo.list_by_job(import_job_id, page, page_size)
    return ApiResponse(
        data=[
            ImportErrorResponse(
                import_error_id=e.import_error_id or 0,
                import_job_id=e.import_job_id,
                row_number=e.row_number,
                external_id=e.external_id,
                error_code=e.error_code,
                error_message=e.error_message,
                retry_count=e.retry_count,
                max_retries=e.max_retries,
                resolved_at=e.resolved_at,
            )
            for e in errors
        ],
        meta=PaginationMeta(page=page, page_size=page_size, total=total),
    )


@router.post("/{import_job_id}/retry", response_model=ApiResponse[RetryImportResponse])
def retry_import(
    import_job_id: int,
    body: RetryImportRequest,
    claims: RequireImportsCreate,
    import_service: ImportService = Depends(get_import_service),
) -> ApiResponse[RetryImportResponse]:
    """Enqueue retry of failed records for an import job."""
    task_id = import_service.enqueue_retry(import_job_id, claims.tenant_id, body.batch_size)
    return ApiResponse(
        data=RetryImportResponse(
            import_job_id=import_job_id,
            celery_task_id=task_id,
            batch_size=body.batch_size,
        )
    )
