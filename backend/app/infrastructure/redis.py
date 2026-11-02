"""Redis: connection pool dùng chung + pool ARQ để enqueue task."""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING, Any

from arq import create_pool
from arq.connections import ArqRedis, RedisSettings
from redis.asyncio import Redis

from app.core.config import get_settings

if TYPE_CHECKING:
    from app.workers.schemas import BaseJobPayload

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
    """Đẩy task cấp thấp cho worker. Ưu tiên dùng `enqueue_job_payload` với schema trong `app.workers.schemas`.

    `job_id` cố định giúp chống enqueue trùng (ARQ bỏ qua nếu job_id đang tồn tại).
    """
    pool = await get_arq_pool()
    return await pool.enqueue_job(function, *args, _job_id=job_id, **kwargs)


async def enqueue_job_payload(payload: BaseJobPayload, *, job_id: str | None = None):
    """Đẩy gói tin chuẩn hóa (Pydantic schema) cho ARQ worker."""
    resolved_job_id = job_id if job_id is not None else payload.build_job_id()
    return await enqueue_task(
        payload.task_name.value,
        payload.to_transport_dict(),
        job_id=resolved_job_id,
    )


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
