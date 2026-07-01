"""Infrastructure health probes for monitoring endpoints."""

from dataclasses import dataclass
from datetime import UTC, datetime

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine

from acip.config.settings import Settings
from acip.shared_kernel.infrastructure.database.async_session import check_async_database_connection
from acip.shared_kernel.infrastructure.health_probes import check_neo4j_connection, check_qdrant_connection
from acip.shared_kernel.infrastructure.redis_client import check_redis_connection


@dataclass(frozen=True)
class ComponentHealth:
    """Health status for a single infrastructure component."""

    name: str
    status: str
    detail: str | None = None


@dataclass(frozen=True)
class SystemHealth:
    """Aggregated system health snapshot."""

    status: str
    components: list[ComponentHealth]
    timestamp: datetime


def _component_status(ok: bool) -> str:
    return "up" if ok else "down"


async def collect_system_health(
    settings: Settings,
    db_engine: AsyncEngine,
    redis_client: Redis,
) -> SystemHealth:
    """Probe database, Redis, Neo4j, Qdrant, and Celery broker configuration."""
    components: list[ComponentHealth] = []

    db_ok = await check_async_database_connection(db_engine)
    components.append(
        ComponentHealth(
            name="database",
            status=_component_status(db_ok),
            detail="async SQL Server",
        )
    )

    redis_ok = await check_redis_connection(redis_client)
    components.append(
        ComponentHealth(
            name="redis",
            status=_component_status(redis_ok),
            detail=settings.redis_url.split("@")[-1] if "@" in settings.redis_url else settings.redis_url,
        )
    )

    neo4j_ok = check_neo4j_connection(settings)
    components.append(
        ComponentHealth(
            name="neo4j",
            status=_component_status(neo4j_ok),
            detail=settings.neo4j_uri,
        )
    )

    qdrant_ok = check_qdrant_connection(settings)
    components.append(
        ComponentHealth(
            name="qdrant",
            status=_component_status(qdrant_ok),
            detail=settings.qdrant_url,
        )
    )

    components.append(
        ComponentHealth(
            name="celery_broker",
            status="configured",
            detail=settings.celery_broker_url,
        )
    )

    critical_ok = db_ok and redis_ok
    optional_ok = neo4j_ok and qdrant_ok
    if critical_ok and optional_ok:
        overall = "healthy"
    elif critical_ok:
        overall = "degraded"
    else:
        overall = "unhealthy"

    return SystemHealth(status=overall, components=components, timestamp=datetime.now(UTC))
