"""Dependency injection container — composition root wiring."""

from dependency_injector import containers, providers
from redis.asyncio import Redis
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import Session, sessionmaker

from acip.config.settings import Settings, get_settings
from acip.shared_kernel.infrastructure.database.async_session import (
    create_async_db_engine,
    create_async_session_factory,
)
from acip.shared_kernel.infrastructure.database.session import (
    create_db_engine,
    create_session_factory,
)
from acip.shared_kernel.infrastructure.encryption import create_field_encryption_service
from acip.shared_kernel.infrastructure.logging import configure_logging
from acip.shared_kernel.infrastructure.redis_client import create_redis_client


class Container(containers.DeclarativeContainer):
    """Application DI container wiring infrastructure dependencies."""

    wiring_config = containers.WiringConfiguration(
        modules=[],
    )

    config: providers.Singleton[Settings] = providers.Singleton(get_settings)

    logging: providers.Resource = providers.Resource(
        configure_logging,
        settings=config,
    )

    db_engine: providers.Singleton[Engine] = providers.Singleton(
        create_db_engine,
        settings=config,
    )

    session_factory: providers.Singleton[sessionmaker[Session]] = providers.Singleton(
        create_session_factory,
        engine=db_engine,
    )

    async_db_engine: providers.Singleton[AsyncEngine] = providers.Singleton(
        create_async_db_engine,
        settings=config,
    )

    async_session_factory: providers.Singleton[async_sessionmaker[AsyncSession]] = providers.Singleton(
        create_async_session_factory,
        engine=async_db_engine,
    )

    redis_client: providers.Singleton[Redis] = providers.Singleton(
        create_redis_client,
        settings=config,
    )

    field_encryption: providers.Singleton = providers.Singleton(
        create_field_encryption_service,
        settings=config,
    )


def create_container() -> Container:
    """Create and initialize the application container."""
    container = Container()
    return container
