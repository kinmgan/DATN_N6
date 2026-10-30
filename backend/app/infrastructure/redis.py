"""Redis: connection pool dùng chung + pool ARQ để enqueue task."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from arq import create_pool
from arq.connections import ArqRedis, RedisSettings
from redis.asyncio import Redis

from app.core.config import get_settings

_arq_pool: ArqRedis | None = None


@lru_cache
def get_redis() -> Redis:
    """Client Redis thường (cache, pub/sub, health check)."""
    return Redis.from_url(get_settings().redis_url, decode_responses=True)


def get_arq_redis_settings() -> RedisSettings:
    return RedisSettings.from_dsn(get_settings().redis_url)


async def get_arq_pool() -> ArqRedis:
    global _arq_pool
    if _arq_pool is None:
        _arq_pool = await create_pool(get_arq_redis_settings())
    return _arq_pool


async def enqueue_task(function: str, *args: Any, job_id: str | None = None, **kwargs: Any):
    """Đẩy task cho worker. `function` là tên hàm đăng ký trong WorkerSettings.functions.

    `job_id` cố định giúp chống enqueue trùng (ARQ bỏ qua nếu job_id đang tồn tại).
    """
    pool = await get_arq_pool()
    return await pool.enqueue_job(function, *args, _job_id=job_id, **kwargs)


async def ping_redis() -> bool:
    return bool(await get_redis().ping())


async def close_redis() -> None:
    global _arq_pool
    if _arq_pool is not None:
        await _arq_pool.close()
        _arq_pool = None
    if get_redis.cache_info().currsize:
        await get_redis().aclose()
        get_redis.cache_clear()
