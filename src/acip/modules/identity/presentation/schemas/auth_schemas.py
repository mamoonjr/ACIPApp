"""Identity API Pydantic schemas."""

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    """Login request body."""

    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=200)


class TokenResponse(BaseModel):
    """Token pair response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    access_expires_at: datetime
    refresh_expires_at: datetime


class RefreshRequest(BaseModel):
    """Refresh token request."""

    refresh_token: str = Field(min_length=1)


class LogoutRequest(BaseModel):
    """Logout request."""

    refresh_token: str = Field(min_length=1)


class CurrentUserResponse(BaseModel):
    """Current user profile response."""

    user_id: int
    tenant_id: int
    username: str
    email: EmailStr
    full_name: str | None
    roles: list[str]
    permissions: list[str]


class CreateUserRequest(BaseModel):
    """Admin create user request."""

    username: str = Field(min_length=3, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)
    full_name: str | None = None
    role_name: str = Field(default="Viewer")


class UserResponse(BaseModel):
    """User list item response."""

    user_id: int
    username: str
    email: EmailStr
    full_name: str | None
    is_active: bool
    roles: list[str]
