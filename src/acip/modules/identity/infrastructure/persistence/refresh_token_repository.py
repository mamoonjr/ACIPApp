"""SQLAlchemy refresh token repository."""

from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from acip.modules.identity.domain.entities.refresh_token import RefreshToken
from acip.modules.identity.domain.repositories.interfaces import IRefreshTokenRepository
from acip.shared_kernel.infrastructure.database.models.security import RefreshTokenModel


class SqlAlchemyRefreshTokenRepository(IRefreshTokenRepository):
    """Refresh token repository."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, token: RefreshToken) -> RefreshToken:
        """Store a new refresh token."""
        model = RefreshTokenModel(
            user_id=token.user_id,
            token_hash=token.token_hash,
            expires_at=token.expires_at,
            created_by_ip=token.created_by_ip,
        )
        self._session.add(model)
        self._session.flush()
        token.refresh_token_id = model.refresh_token_id
        token.issued_at = model.issued_at
        return token

    def get_by_hash(self, token_hash: bytes) -> RefreshToken | None:
        """Find token by hash."""
        stmt = select(RefreshTokenModel).where(
            RefreshTokenModel.token_hash == token_hash,
            RefreshTokenModel.revoked_at.is_(None),
        )
        model = self._session.scalar(stmt)
        if model is None:
            return None
        return self._to_entity(model)

    def revoke(self, refresh_token_id: int, replaced_by_id: int | None = None) -> None:
        """Revoke a refresh token."""
        model = self._session.get(RefreshTokenModel, refresh_token_id)
        if model is None:
            return
        model.revoked_at = datetime.now(UTC)
        model.replaced_by_token_id = replaced_by_id
        self._session.flush()

    def revoke_all_for_user(self, user_id: int) -> None:
        """Revoke all active tokens for a user."""
        stmt = (
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.user_id == user_id,
                RefreshTokenModel.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(UTC))
        )
        self._session.execute(stmt)
        self._session.flush()

    def _to_entity(self, model: RefreshTokenModel) -> RefreshToken:
        return RefreshToken(
            refresh_token_id=model.refresh_token_id,
            user_id=model.user_id,
            token_hash=model.token_hash,
            issued_at=model.issued_at,
            expires_at=model.expires_at,
            revoked_at=model.revoked_at,
            replaced_by_token_id=model.replaced_by_token_id,
            created_by_ip=model.created_by_ip,
        )
