"""SQLAlchemy import error repository."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from acip.modules.etl.domain.entities.import_error import ImportError
from acip.modules.etl.domain.services.interfaces import IImportErrorRepository
from acip.shared_kernel.infrastructure.database.models.import_job import ImportErrorModel


class SqlAlchemyImportErrorRepository(IImportErrorRepository):
    """Persist import errors for retry and reporting."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, error: ImportError) -> ImportError:
        model = ImportErrorModel(
            import_job_id=error.import_job_id,
            row_number=error.row_number,
            external_id=error.external_id,
            raw_payload=error.raw_payload,
            error_code=error.error_code,
            error_message=error.error_message,
            retry_count=error.retry_count,
            max_retries=error.max_retries,
            next_retry_at=error.next_retry_at,
        )
        self._session.add(model)
        self._session.flush()
        error.import_error_id = model.import_error_id
        return error

    def add_many(self, errors: list[ImportError]) -> None:
        for error in errors:
            self.add(error)

    def list_pending_retry(self, import_job_id: int, limit: int) -> list[ImportError]:
        stmt = (
            select(ImportErrorModel)
            .where(
                ImportErrorModel.import_job_id == import_job_id,
                ImportErrorModel.resolved_at.is_(None),
                ImportErrorModel.retry_count < ImportErrorModel.max_retries,
            )
            .limit(limit)
        )
        return [self._to_entity(m) for m in self._session.scalars(stmt).all()]

    def count_by_error_code(self, import_job_id: int) -> dict[str, int]:
        stmt = (
            select(ImportErrorModel.error_code, func.count())
            .where(ImportErrorModel.import_job_id == import_job_id)
            .group_by(ImportErrorModel.error_code)
        )
        return {row[0]: row[1] for row in self._session.execute(stmt).all()}

    def update(self, error: ImportError) -> ImportError:
        if error.import_error_id is None:
            raise ValueError("import_error_id required for update")
        model = self._session.get(ImportErrorModel, error.import_error_id)
        if model is None:
            raise ValueError(f"ImportError {error.import_error_id} not found")
        model.retry_count = error.retry_count
        model.next_retry_at = error.next_retry_at
        model.resolved_at = error.resolved_at
        self._session.flush()
        return error

    def list_by_job(
        self,
        import_job_id: int,
        page: int,
        page_size: int,
    ) -> tuple[list[ImportError], int]:
        from sqlalchemy import func

        total = self._session.scalar(
            select(func.count())
            .select_from(ImportErrorModel)
            .where(ImportErrorModel.import_job_id == import_job_id)
        )
        total = total or 0
        offset = (page - 1) * page_size
        stmt = (
            select(ImportErrorModel)
            .where(ImportErrorModel.import_job_id == import_job_id)
            .order_by(ImportErrorModel.import_error_id)
            .offset(offset)
            .limit(page_size)
        )
        errors = [self._to_entity(m) for m in self._session.scalars(stmt).all()]
        return errors, total

    def _to_entity(self, model: ImportErrorModel) -> ImportError:
        return ImportError(
            import_error_id=model.import_error_id,
            import_job_id=model.import_job_id,
            row_number=model.row_number,
            external_id=model.external_id,
            raw_payload=model.raw_payload,
            error_code=model.error_code,
            error_message=model.error_message,
            retry_count=model.retry_count,
            max_retries=model.max_retries,
            next_retry_at=model.next_retry_at,
            resolved_at=model.resolved_at,
        )
