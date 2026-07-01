"""FastAPI dependency providers."""

from collections.abc import Generator

from fastapi import Request
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from acip.config.settings import Settings
from acip.container import Container
from acip.shared_kernel.infrastructure.encryption import IFieldEncryptionService


def _get_container(request: Request) -> Container:
    """Resolve the application DI container from FastAPI app state."""
    return request.app.state.container


def get_settings_dependency(request: Request) -> Settings:
    """Provide application settings to route handlers."""
    return _get_container(request).config()


def get_db_engine(request: Request) -> Engine:
    """Provide the SQLAlchemy engine to route handlers."""
    return _get_container(request).db_engine()


def get_db_session(request: Request) -> Generator[Session, None, None]:
    """Yield a database session per request."""
    session_factory: sessionmaker[Session] = _get_container(request).session_factory()
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


def get_field_encryption_service(request: Request) -> IFieldEncryptionService:
    """Provide the field encryption service."""
    return _get_container(request).field_encryption()
