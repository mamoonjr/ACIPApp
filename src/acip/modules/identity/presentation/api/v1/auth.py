"""Authentication API routes."""

from fastapi import APIRouter, Depends, Request

from acip.config.settings import Settings
from acip.modules.identity.application.dtos.auth_dtos import (
    LoginCommand,
    LogoutCommand,
    RefreshCommand,
)
from acip.modules.identity.application.services.auth_service import AuthService
from acip.modules.identity.presentation.dependencies import (
    CurrentUserClaims,
    get_auth_service_with_tokens,
    get_settings_dependency,
)
from acip.modules.identity.presentation.schemas.auth_schemas import (
    CurrentUserResponse,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    TokenResponse,
)
from acip.presentation.responses import ApiResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _client_info(request: Request) -> tuple[str | None, str | None]:
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    return ip, user_agent


@router.post("/login", response_model=ApiResponse[TokenResponse])
def login(
    body: LoginRequest,
    request: Request,
    auth_service: AuthService = Depends(get_auth_service_with_tokens),
    settings: Settings = Depends(get_settings_dependency),
) -> ApiResponse[TokenResponse]:
    """Authenticate user and return JWT access + refresh tokens."""
    ip, ua = _client_info(request)
    result = auth_service.login(
        LoginCommand(
            username=body.username,
            password=body.password,
            tenant_id=settings.default_tenant_id,
            ip_address=ip,
            user_agent=ua,
        )
    )
    return ApiResponse(
        data=TokenResponse(
            access_token=result.access_token,
            refresh_token=result.refresh_token,
            token_type=result.token_type,
            access_expires_at=result.access_expires_at,
            refresh_expires_at=result.refresh_expires_at,
        )
    )


@router.post("/refresh", response_model=ApiResponse[TokenResponse])
def refresh_tokens(
    body: RefreshRequest,
    request: Request,
    auth_service: AuthService = Depends(get_auth_service_with_tokens),
) -> ApiResponse[TokenResponse]:
    """Issue new access token using refresh token."""
    ip, ua = _client_info(request)
    result = auth_service.refresh(
        RefreshCommand(refresh_token=body.refresh_token, ip_address=ip, user_agent=ua)
    )
    return ApiResponse(
        data=TokenResponse(
            access_token=result.access_token,
            refresh_token=result.refresh_token,
            token_type=result.token_type,
            access_expires_at=result.access_expires_at,
            refresh_expires_at=result.refresh_expires_at,
        )
    )


@router.post("/logout", response_model=ApiResponse[dict[str, str]])
def logout(
    body: LogoutRequest,
    request: Request,
    claims: CurrentUserClaims,
    auth_service: AuthService = Depends(get_auth_service_with_tokens),
    settings: Settings = Depends(get_settings_dependency),
) -> ApiResponse[dict[str, str]]:
    """Revoke refresh token and end session."""
    ip, ua = _client_info(request)
    auth_service.logout(
        LogoutCommand(
            refresh_token=body.refresh_token,
            user_id=claims.user_id,
            tenant_id=settings.default_tenant_id,
            ip_address=ip,
            user_agent=ua,
        )
    )
    return ApiResponse(data={"message": "Logged out successfully"})


@router.get("/me", response_model=ApiResponse[CurrentUserResponse])
def current_user(
    claims: CurrentUserClaims,
    auth_service: AuthService = Depends(get_auth_service_with_tokens),
) -> ApiResponse[CurrentUserResponse]:
    """Return the currently authenticated user profile."""
    user = auth_service.get_current_user(claims.user_id)
    return ApiResponse(
        data=CurrentUserResponse(
            user_id=user.user_id,
            tenant_id=user.tenant_id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            roles=user.roles,
            permissions=user.permissions,
        )
    )
