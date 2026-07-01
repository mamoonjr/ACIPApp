"""ETL module FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session
from acip.modules.audit.application.services.audit_service import AuditService
from acip.modules.audit.infrastructure.persistence.audit_repository import SqlAlchemyAuditRepository
from acip.modules.etl.application.services.data_quality_service import DataQualityReportService
from acip.modules.etl.application.services.import_service import ImportService
from acip.modules.etl.infrastructure.factory import (
    build_data_quality_service,
    build_import_service,
)
from acip.modules.etl.infrastructure.persistence.import_error_repository import (
    SqlAlchemyImportErrorRepository,
)
from acip.modules.identity.domain.services.interfaces import AccessTokenClaims
from acip.modules.identity.presentation.dependencies import get_db_session
from acip.modules.identity.presentation.permissions import require_permission

RequireImportsCreate = Annotated[AccessTokenClaims, Depends(require_permission("imports.create"))]
RequireImportsRead = Annotated[AccessTokenClaims, Depends(require_permission("imports.read"))]


def get_import_service(
    session: Session = Depends(get_db_session),
) -> ImportService:
    """Provide ImportService with Celery dispatcher."""
    return build_import_service(session)


def get_data_quality_service(
    session: Session = Depends(get_db_session),
) -> DataQualityReportService:
    """Provide data quality report service."""
    return build_data_quality_service(session)


def get_import_error_repository(
    session: Session = Depends(get_db_session),
) -> SqlAlchemyImportErrorRepository:
    """Provide import error repository."""
    return SqlAlchemyImportErrorRepository(session)


def get_audit_service(session: Session = Depends(get_db_session)) -> AuditService:
    """Provide audit service for import operations."""
    return AuditService(SqlAlchemyAuditRepository(session))
