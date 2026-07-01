"""SQLAlchemy import job repository."""

from sqlalchemy.orm import Session

from acip.modules.etl.domain.entities.import_job import ImportJob
from acip.modules.etl.domain.enums.import_status import ImportStatus
from acip.modules.etl.domain.enums.record_type import RecordType
from acip.modules.etl.domain.enums.source_type import SourceType
from acip.modules.etl.domain.services.interfaces import IImportJobRepository
from acip.shared_kernel.infrastructure.database.models.import_job import ImportJobModel


class SqlAlchemyImportJobRepository(IImportJobRepository):
    """Persist import jobs to SQL Server."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, import_job_id: int) -> ImportJob | None:
        model = self._session.get(ImportJobModel, import_job_id)
        if model is None:
            return None
        return self._to_entity(model)

    def add(self, job: ImportJob) -> ImportJob:
        model = ImportJobModel(
            tenant_id=job.tenant_id,
            job_name=job.job_name,
            record_type=job.record_type.value,
            source_type=job.source_type.value,
            source_location=job.source_location,
            plugin_id=job.plugin_id,
            status=job.status.value,
            created_by_user_id=job.created_by_user_id,
        )
        self._session.add(model)
        self._session.flush()
        job.import_job_id = model.import_job_id
        return job

    def update(self, job: ImportJob) -> ImportJob:
        if job.import_job_id is None:
            raise ValueError("import_job_id required for update")
        model = self._session.get(ImportJobModel, job.import_job_id)
        if model is None:
            raise ValueError(f"ImportJob {job.import_job_id} not found")
        model.status = job.status.value
        model.total_records = job.total_records
        model.success_count = job.success_count
        model.failed_count = job.failed_count
        model.skipped_count = job.skipped_count
        model.started_at = job.started_at
        model.completed_at = job.completed_at
        self._session.flush()
        return job

    def _to_entity(self, model: ImportJobModel) -> ImportJob:
        return ImportJob(
            import_job_id=model.import_job_id,
            tenant_id=model.tenant_id,
            job_name=model.job_name,
            record_type=RecordType(model.record_type),
            source_type=SourceType(model.source_type),
            source_location=model.source_location,
            plugin_id=model.plugin_id,
            status=ImportStatus(model.status),
            total_records=model.total_records,
            success_count=model.success_count,
            failed_count=model.failed_count,
            skipped_count=model.skipped_count,
            started_at=model.started_at,
            completed_at=model.completed_at,
            created_by_user_id=model.created_by_user_id,
        )
