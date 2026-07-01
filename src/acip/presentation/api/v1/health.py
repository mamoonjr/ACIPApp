"""Health check API routes."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.engine import Engine

from acip.config.settings import Settings
from acip.presentation.dependencies import get_db_engine, get_settings_dependency
from acip.presentation.responses import ApiResponse
from acip.shared_kernel.infrastructure.database.session import check_database_connection
from acip.shared_kernel.infrastructure.logging import get_logger

logger = get_logger(__name__)

router = APIRouter(tags=["Health"])


class HealthData(BaseModel):
    """Liveness probe response data."""

    status: str
    app_name: str
    version: str
    environment: str
    timestamp: datetime


class ReadinessData(BaseModel):
    """Readiness probe response data."""

    status: str
    database: str
    timestamp: datetime


@router.get("/health", response_model=ApiResponse[HealthData])
def health_check(
    settings: Settings = Depends(get_settings_dependency),
) -> ApiResponse[HealthData]:
    """Liveness probe — returns 200 when the API process is running."""
    from acip import __version__

    return ApiResponse(
        data=HealthData(
            status="healthy",
            app_name=settings.app_name,
            version=__version__,
            environment=settings.app_env,
            timestamp=datetime.now(UTC),
        ),
    )


@router.get("/ready", response_model=ApiResponse[ReadinessData])
def readiness_check(
    engine: Engine = Depends(get_db_engine),
) -> ApiResponse[ReadinessData]:
    """Readiness probe — verifies database connectivity."""
    db_ok = check_database_connection(engine)
    status = "ready" if db_ok else "not_ready"
    database_status = "connected" if db_ok else "disconnected"

    if not db_ok:
        logger.warning("readiness_check_failed", database=database_status)

    return ApiResponse(
        data=ReadinessData(
            status=status,
            database=database_status,
            timestamp=datetime.now(UTC),
        ),
    )
