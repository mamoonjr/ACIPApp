"""Redis client factory for caching and health checks."""

from redis.asyncio import Redis

from acip.config.settings import Settings


def create_redis_client(settings: Settings) -> Redis:
    """Create async Redis client from settings."""
    return Redis.from_url(settings.redis_url, decode_responses=True)


async def check_redis_connection(client: Redis) -> bool:
    """Return True if Redis responds to PING."""
    try:
        return await client.ping() is True
    except Exception:
        return False
