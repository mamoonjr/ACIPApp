"""Async FastAPI dependencies for query APIs."""

from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from acip.modules.analytics.application.services.cdr_analytics_engine import CdrAnalyticsEngine
from acip.modules.analytics.infrastructure.persistence.analytics_repositories import (
    AsyncDashboardRepository,
    AsyncStatisticsRepository,
)
from acip.modules.analytics.infrastructure.persistence.cdr_analytics_repository import (
    AsyncCdrAnalyticsRepository,
)
from acip.modules.communication.application.services.cdr_query_service import CdrQueryService
from acip.modules.communication.application.services.phone_search_service import PhoneSearchService
from acip.modules.communication.application.services.sms_query_service import SmsQueryService
from acip.modules.communication.infrastructure.persistence.cdr_read_repository import AsyncCdrReadRepository
from acip.modules.communication.infrastructure.persistence.phone_read_repository import AsyncPhoneReadRepository
from acip.modules.communication.infrastructure.persistence.sms_read_repository import AsyncSmsReadRepository
from acip.modules.investigation.infrastructure.persistence.investigation_repositories import (
    AsyncRelationshipRepository,
    AsyncRiskRepository,
    AsyncTimelineRepository,
)
from acip.modules.reports.application.services.report_service import ReportService
from acip.shared_kernel.infrastructure.redis_client import Redis, create_redis_client
from acip.config.settings import Settings
from acip.presentation.dependencies import get_settings_dependency


def _async_session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    return request.app.state.container.async_session_factory()


async def get_async_db_session(
    request: Request,
) -> AsyncGenerator[AsyncSession, None]:
    """Yield an async transactional database session."""
    factory = _async_session_factory(request)
    session = factory()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        try:
            await session.close()
        except Exception:
            await session.rollback()


AsyncDbSession = Annotated[AsyncSession, Depends(get_async_db_session)]


async def get_cdr_query_service(session: AsyncDbSession) -> CdrQueryService:
    return CdrQueryService(AsyncCdrReadRepository(session))


async def get_sms_query_service(session: AsyncDbSession) -> SmsQueryService:
    return SmsQueryService(AsyncSmsReadRepository(session))


async def get_phone_search_service(session: AsyncDbSession) -> PhoneSearchService:
    return PhoneSearchService(AsyncPhoneReadRepository(session))


async def get_timeline_repository(session: AsyncDbSession) -> AsyncTimelineRepository:
    return AsyncTimelineRepository(session)


async def get_relationship_repository(session: AsyncDbSession) -> AsyncRelationshipRepository:
    return AsyncRelationshipRepository(session)


async def get_risk_repository(session: AsyncDbSession) -> AsyncRiskRepository:
    return AsyncRiskRepository(session)


async def get_statistics_repository(session: AsyncDbSession) -> AsyncStatisticsRepository:
    return AsyncStatisticsRepository(session)


async def get_dashboard_repository(session: AsyncDbSession) -> AsyncDashboardRepository:
    return AsyncDashboardRepository(session)


async def get_redis_client(
    settings: Settings = Depends(get_settings_dependency),
) -> AsyncGenerator[Redis, None]:
    """Yield async Redis client per request."""
    client = create_redis_client(settings)
    try:
        yield client
    finally:
        await client.aclose()


async def get_cdr_analytics_engine(
    session: AsyncDbSession,
    redis: Annotated[Redis, Depends(get_redis_client)],
) -> CdrAnalyticsEngine:
    """CDR analytics engine with Redis response cache."""
    return CdrAnalyticsEngine(AsyncCdrAnalyticsRepository(session), redis=redis)


async def get_report_service(session: AsyncDbSession) -> ReportService:
    return ReportService(session)

