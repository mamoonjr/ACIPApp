"""Permission-based FastAPI dependencies."""

from collections.abc import Callable

from acip.modules.identity.domain.services.interfaces import AccessTokenClaims
from acip.modules.identity.presentation.dependencies import CurrentUserClaims
from acip.shared_kernel.domain.exceptions import AuthorizationError


def require_permission(permission: str) -> Callable[..., AccessTokenClaims]:
    """Return a dependency that enforces a single permission."""

    def _check(claims: CurrentUserClaims) -> AccessTokenClaims:
        if permission not in claims.permissions:
            raise AuthorizationError(f"Missing permission: {permission}")
        return claims

    return _check
