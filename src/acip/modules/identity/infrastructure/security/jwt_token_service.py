"""JWT token service implementation."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import jwt

from acip.config.settings import Settings
from acip.modules.identity.domain.services.interfaces import (
    AccessTokenClaims,
    ITokenService,
    TokenPair,
)
from acip.shared_kernel.domain.exceptions import ValidationError


class JwtTokenService(ITokenService):
    """JWT access tokens with opaque refresh tokens."""

    def __init__(self, settings: Settings) -> None:
        self._secret = settings.jwt_secret_key.get_secret_value()
        self._access_minutes = settings.jwt_access_token_expire_minutes
        self._refresh_days = settings.jwt_refresh_token_expire_days
        self._algorithm = "HS256"

    def create_token_pair(
        self,
        user_id: int,
        tenant_id: int,
        username: str,
        roles: list[str],
        permissions: list[str],
    ) -> TokenPair:
        """Create signed access JWT and opaque refresh token."""
        now = datetime.now(UTC)
        access_expires = now + timedelta(minutes=self._access_minutes)
        refresh_expires = now + timedelta(days=self._refresh_days)

        access_payload = {
            "sub": str(user_id),
            "tenant_id": tenant_id,
            "username": username,
            "roles": roles,
            "permissions": permissions,
            "type": "access",
            "iat": now,
            "exp": access_expires,
        }
        access_token = jwt.encode(access_payload, self._secret, algorithm=self._algorithm)
        refresh_token = secrets.token_urlsafe(64)

        return TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            access_expires_at=access_expires,
            refresh_expires_at=refresh_expires,
        )

    def decode_access_token(self, token: str) -> AccessTokenClaims:
        """Validate and decode an access token."""
        try:
            payload = jwt.decode(token, self._secret, algorithms=[self._algorithm])
        except jwt.PyJWTError as exc:
            raise ValidationError("Invalid or expired access token") from exc

        if payload.get("type") != "access":
            raise ValidationError("Invalid token type")

        exp = datetime.fromtimestamp(payload["exp"], tz=UTC)
        return AccessTokenClaims(
            user_id=int(payload["sub"]),
            tenant_id=int(payload["tenant_id"]),
            username=str(payload["username"]),
            roles=tuple(payload.get("roles", [])),
            permissions=tuple(payload.get("permissions", [])),
            expires_at=exp,
        )

    def hash_refresh_token(self, token: str) -> bytes:
        """Return SHA-256 hash of refresh token for storage."""
        return hashlib.sha256(token.encode()).digest()
