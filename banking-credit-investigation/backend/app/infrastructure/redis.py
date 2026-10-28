"""Redis connection pool dùng chung (cache, pub/sub SSE, ARQ)."""
from redis.asyncio import ConnectionPool, Redis

from app.core.config import settings

_pool: ConnectionPool = ConnectionPool.from_url(settings.redis_url, decode_responses=True)


def get_redis() -> Redis:
    return Redis(connection_pool=_pool)


async def check_redis() -> bool:
    return bool(await get_redis().ping())


async def close_redis() -> None:
    await _pool.disconnect()
