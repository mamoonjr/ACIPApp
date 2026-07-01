"""ETL service factory — shared wiring for API and Celery workers."""

from sqlalchemy.orm import Session

from acip.config.settings import Settings
from acip.modules.etl.application.services.data_quality_service import DataQualityReportService
from acip.modules.etl.application.services.etl_pipeline import EtlPipeline
from acip.modules.etl.application.services.import_service import ImportService
from acip.modules.etl.application.services.retry_service import RetryService
from acip.modules.etl.infrastructure.hashing.record_hash_service import RecordHashService
from acip.modules.etl.infrastructure.loaders.bulk_cdr_loader import BulkCdrLoader
from acip.modules.etl.infrastructure.loaders.bulk_sms_loader import BulkSmsLoader
from acip.modules.etl.infrastructure.loaders.phone_resolver import PhoneResolver
from acip.modules.etl.infrastructure.normalization.phone_normalization_service import (
    PhoneNormalizationService,
)
from acip.modules.etl.infrastructure.persistence.import_error_repository import (
    SqlAlchemyImportErrorRepository,
)
from acip.modules.etl.infrastructure.persistence.import_job_repository import (
    SqlAlchemyImportJobRepository,
)
from acip.modules.etl.infrastructure.plugins.registry import create_default_plugin_registry
from acip.modules.etl.infrastructure.validation.cdr_record_validator import CdrRecordValidator
from acip.modules.etl.infrastructure.validation.sms_record_validator import SmsRecordValidator


def build_etl_pipeline(session: Session, settings: Settings) -> EtlPipeline:
    """Construct a fully wired ETL pipeline for the given session."""
    return EtlPipeline(
        job_repository=SqlAlchemyImportJobRepository(session),
        error_repository=SqlAlchemyImportErrorRepository(session),
        plugin_registry=create_default_plugin_registry(),
        phone_normalizer=PhoneNormalizationService(),
        hash_service=RecordHashService(),
        cdr_validator=CdrRecordValidator(),
        sms_validator=SmsRecordValidator(),
        cdr_loader=BulkCdrLoader(session),
        sms_loader=BulkSmsLoader(session),
        phone_resolver=PhoneResolver(session),
        batch_size=settings.etl_batch_size,
        default_region=settings.etl_default_region,
        source_system="acip-etl",
    )


def build_import_service(session: Session) -> ImportService:
    """Construct ImportService with Celery dispatcher."""
    from acip.modules.etl.infrastructure.workers.celery_dispatcher import CeleryImportTaskDispatcher

    return ImportService(
        job_repository=SqlAlchemyImportJobRepository(session),
        task_dispatcher=CeleryImportTaskDispatcher(),
    )


def build_data_quality_service(session: Session) -> DataQualityReportService:
    """Construct data quality report service."""
    return DataQualityReportService(
        job_repository=SqlAlchemyImportJobRepository(session),
        error_repository=SqlAlchemyImportErrorRepository(session),
    )


def build_retry_service(session: Session, settings: Settings) -> RetryService:
    """Construct retry service bound to pipeline."""
    return RetryService(
        job_repository=SqlAlchemyImportJobRepository(session),
        error_repository=SqlAlchemyImportErrorRepository(session),
        pipeline=build_etl_pipeline(session, settings),
    )
