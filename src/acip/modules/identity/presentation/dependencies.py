"""Identity and auth FastAPI dependencies."""

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, sessionmaker

from acip.config.settings import Settings
from acip.modules.audit.application.services.audit_service import AuditService
from acip.modules.audit.infrastructure.persistence.audit_repository import SqlAlchemyAuditRepository
from acip.modules.identity.application.services.auth_service import AuthService
from acip.modules.identity.domain.services.interfaces import AccessTokenClaims, ITokenService
from acip.modules.identity.infrastructure.persistence.refresh_token_repository import (
    SqlAlchemyRefreshTokenRepository,
)
from acip.modules.identity.infrastructure.persistence.role_repository import SqlAlchemyRoleRepository
from acip.modules.identity.infrastructure.persistence.user_repository import SqlAlchemyUserRepository
from acip.modules.identity.infrastructure.security.argon2_password_hasher import Argon2PasswordHasher
from acip.presentation.dependencies import get_settings_dependency
from acip.shared_kernel.domain.exceptions import AuthenticationError, ValidationError

_bearer = HTTPBearer(auto_error=False)


def _session_factory(request: Request) -> sessionmaker[Session]:
    return request.app.state.container.session_factory()


def get_db_session(request: Request) -> Generator[Session, None, None]:
    """Yield a transactional database session."""
    factory = _session_factory(request)
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

def get_token_service(
    settings: Settings = Depends(get_settings_dependency),
) -> ITokenService:
    """Provide JWT token service."""
    from acip.modules.identity.infrastructure.security.jwt_token_service import JwtTokenService

    return JwtTokenService(settings)


def get_auth_service_with_tokens(
    session: Session = Depends(get_db_session),
    token_service: ITokenService = Depends(get_token_service),
) -> AuthService:
    """Build AuthService with JWT token service."""
    audit_repo = SqlAlchemyAuditRepository(session)
    audit_service = AuditService(audit_repo)
    return AuthService(
        user_repository=SqlAlchemyUserRepository(session),
        refresh_token_repository=SqlAlchemyRefreshTokenRepository(session),
        role_repository=SqlAlchemyRoleRepository(session),
        token_service=token_service,
        password_hasher=Argon2PasswordHasher(),
        audit_service=audit_service,
    )


def get_current_user_claims(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    token_service: ITokenService = Depends(get_token_service),
) -> AccessTokenClaims:
    """Validate bearer token and return claims."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise ValidationError("Missing or invalid authorization header")
    return token_service.decode_access_token(credentials.credentials)


CurrentUserClaims = Annotated[AccessTokenClaims, Depends(get_current_user_claims)]
