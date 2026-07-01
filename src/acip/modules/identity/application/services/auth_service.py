"""Authentication application service."""

from datetime import UTC, datetime, timedelta

from acip.modules.audit.application.services.audit_service import AuditService
from acip.modules.identity.application.dtos.auth_dtos import (
    CurrentUserDTO,
    LoginCommand,
    LoginResult,
    LogoutCommand,
    RefreshCommand,
)
from acip.modules.identity.domain.entities.refresh_token import RefreshToken
from acip.modules.identity.domain.repositories.interfaces import (
    IRefreshTokenRepository,
    IRoleRepository,
    IUserRepository,
)
from acip.modules.identity.domain.services.interfaces import ITokenService
from acip.modules.identity.infrastructure.security.argon2_password_hasher import Argon2PasswordHasher
from acip.shared_kernel.domain.exceptions import AuthenticationError, NotFoundError

_MAX_FAILED_ATTEMPTS = 5
_LOCKOUT_MINUTES = 15


class AuthService:
    """Handles login, logout, token refresh, and current user resolution."""

    def __init__(
        self,
        user_repository: IUserRepository,
        refresh_token_repository: IRefreshTokenRepository,
        role_repository: IRoleRepository,
        token_service: ITokenService,
        password_hasher: Argon2PasswordHasher,
        audit_service: AuditService,
    ) -> None:
        self._users = user_repository
        self._refresh_tokens = refresh_token_repository
        self._roles = role_repository
        self._tokens = token_service
        self._password_hasher = password_hasher
        self._audit = audit_service

    def login(self, command: LoginCommand) -> LoginResult:
        """Authenticate user and issue token pair."""
        user = self._users.get_by_username(command.tenant_id, command.username)
        now = datetime.now(UTC)

        if user is None or not user.is_active:
            if user is not None:
                self._audit.log_login(command.tenant_id, user.user_id or 0, command.ip_address, command.user_agent, False)
            raise AuthenticationError("Invalid username or password")

        if user.is_locked(now):
            raise AuthenticationError("Account is temporarily locked")

        if not self._password_hasher.verify(command.password, user.password_hash):
            user.failed_login_count += 1
            if user.failed_login_count >= _MAX_FAILED_ATTEMPTS:
                user.locked_until = now + timedelta(minutes=_LOCKOUT_MINUTES)
            self._users.update(user)
            self._audit.log_login(command.tenant_id, user.user_id or 0, command.ip_address, command.user_agent, False)
            raise AuthenticationError("Invalid username or password")

        user.failed_login_count = 0
        user.locked_until = None
        user.last_login_at = now
        self._users.update(user)

        roles = self._users.get_role_names(user.user_id or 0)
        permissions = self._roles.get_permissions_for_user(user.user_id or 0)
        pair = self._tokens.create_token_pair(
            user_id=user.user_id or 0,
            tenant_id=user.tenant_id,
            username=user.username,
            roles=roles,
            permissions=permissions,
        )

        self._refresh_tokens.add(
            RefreshToken(
                user_id=user.user_id or 0,
                token_hash=self._tokens.hash_refresh_token(pair.refresh_token),
                expires_at=pair.refresh_expires_at,
                created_by_ip=command.ip_address,
            )
        )
        self._audit.log_login(command.tenant_id, user.user_id or 0, command.ip_address, command.user_agent, True)

        return LoginResult(
            access_token=pair.access_token,
            refresh_token=pair.refresh_token,
            token_type="bearer",
            access_expires_at=pair.access_expires_at,
            refresh_expires_at=pair.refresh_expires_at,
        )

    def refresh(self, command: RefreshCommand) -> LoginResult:
        """Rotate refresh token and issue new access token."""
        token_hash = self._tokens.hash_refresh_token(command.refresh_token)
        stored = self._refresh_tokens.get_by_hash(token_hash)
        now = datetime.now(UTC)

        if stored is None or stored.revoked_at is not None or stored.expires_at < now:
            raise AuthenticationError("Invalid or expired refresh token")

        user = self._users.get_by_id(stored.user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("User account is not active")

        roles = self._users.get_role_names(user.user_id or 0)
        permissions = self._roles.get_permissions_for_user(user.user_id or 0)
        pair = self._tokens.create_token_pair(
            user_id=user.user_id or 0,
            tenant_id=user.tenant_id,
            username=user.username,
            roles=roles,
            permissions=permissions,
        )

        new_token = RefreshToken(
            user_id=user.user_id or 0,
            token_hash=self._tokens.hash_refresh_token(pair.refresh_token),
            expires_at=pair.refresh_expires_at,
            created_by_ip=command.ip_address,
        )
        self._refresh_tokens.add(new_token)
        if stored.refresh_token_id is not None:
            self._refresh_tokens.revoke(stored.refresh_token_id, new_token.refresh_token_id)

        self._audit.log_token_refresh(user.tenant_id, user.user_id or 0)

        return LoginResult(
            access_token=pair.access_token,
            refresh_token=pair.refresh_token,
            token_type="bearer",
            access_expires_at=pair.access_expires_at,
            refresh_expires_at=pair.refresh_expires_at,
        )

    def logout(self, command: LogoutCommand) -> None:
        """Revoke refresh token on logout."""
        token_hash = self._tokens.hash_refresh_token(command.refresh_token)
        stored = self._refresh_tokens.get_by_hash(token_hash)
        if stored is not None and stored.refresh_token_id is not None:
            self._refresh_tokens.revoke(stored.refresh_token_id)
        self._audit.log_logout(command.tenant_id, command.user_id, command.ip_address, command.user_agent)

    def get_current_user(self, user_id: int) -> CurrentUserDTO:
        """Load current user profile with roles and permissions."""
        user = self._users.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User", user_id)
        roles = self._users.get_role_names(user_id)
        permissions = self._roles.get_permissions_for_user(user_id)
        return CurrentUserDTO(
            user_id=user.user_id or 0,
            tenant_id=user.tenant_id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            roles=roles,
            permissions=permissions,
        )
