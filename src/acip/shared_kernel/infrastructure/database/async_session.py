"""Async SQLAlchemy engine and session management."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy import text

from acip.config.settings import Settings


def to_async_database_url(sync_url: str) -> str:
    """Convert sync SQL Server URL to async aioodbc dialect."""
    if "mssql+aioodbc" in sync_url:
        return sync_url
    return sync_url.replace("mssql+pyodbc", "mssql+aioodbc")


def create_async_db_engine(settings: Settings) -> AsyncEngine:
    """Create async SQLAlchemy engine from application settings."""
    return create_async_engine(
        to_async_database_url(settings.database_url),
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
        echo=settings.app_debug,
    )


def create_async_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Create async session factory bound to the given engine."""
    return async_sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


@asynccontextmanager
async def async_session_scope(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession, None]:
    """Provide a transactional async scope."""
    session = session_factory()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


async def check_async_database_connection(engine: AsyncEngine) -> bool:
    """Return True if the database is reachable via async engine."""
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
