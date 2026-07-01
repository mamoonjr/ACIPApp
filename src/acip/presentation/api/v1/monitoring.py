"""System monitoring API routes."""

from datetime import datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine

from acip.config.settings import Settings
from acip.presentation.dependencies import get_settings_dependency
from acip.presentation.api.dependencies.async_db import get_redis_client
from acip.presentation.responses import ApiResponse
from acip.shared_kernel.infrastructure.monitoring import collect_system_health

router = APIRouter(prefix="/monitoring", tags=["Monitoring"])


class ComponentHealthSchema(BaseModel):
    name: str
    status: str
    detail: str | None = None


class SystemHealthSchema(BaseModel):
    status: str
    components: list[ComponentHealthSchema]
    timestamp: datetime


@router.get("/health", response_model=ApiResponse[SystemHealthSchema])
async def system_health(
    request: Request,
    settings: Settings = Depends(get_settings_dependency),
    redis_client: Redis = Depends(get_redis_client),
) -> ApiResponse[SystemHealthSchema]:
    """Detailed infrastructure health for operations monitoring."""
    engine: AsyncEngine = request.app.state.container.async_db_engine()
    health = await collect_system_health(settings, engine, redis_client)
    return ApiResponse(
        data=SystemHealthSchema(
            status=health.status,
            components=[ComponentHealthSchema.model_validate(c.__dict__) for c in health.components],
            timestamp=health.timestamp,
        )
    )
