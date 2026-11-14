"""Redis: connection pool dùng chung + pool ARQ để enqueue task."""

from __future__ import annotations

from collections.abc import AsyncIterator
from functools import lru_cache
import json
import logging
from typing import TYPE_CHECKING, Any

from arq import create_pool
from arq.connections import ArqRedis, RedisSettings
from redis.asyncio import Redis

from app.core.config import get_settings

if TYPE_CHECKING:
    from app.workers.schemas import BaseJobPayload

logger = logging.getLogger(__name__)

WORKSPACE_EVENTS_CHANNEL = "credit:workspace_events"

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


async def publish_workspace_event(event: dict[str, Any]) -> None:
    """Phát sự kiện realtime (예: workspace_ready) qua Redis Pub/Sub cho Admin Portal."""
    try:
        payload = json.dumps(event, default=str)
        await get_redis().publish(WORKSPACE_EVENTS_CHANNEL, payload)
    except Exception as e:  # noqa: BLE001
        logger.warning("publish_workspace_event_failed", extra={"error": str(e), "event": event})


async def subscribe_workspace_events(poll_timeout: float = 15.0) -> AsyncIterator[dict[str, Any] | None]:
    """Lắng nghe sự kiện realtime từ Redis Pub/Sub. Yield `None` mỗi `poll_timeout` giây để gửi heartbeat."""
    pubsub = get_redis().pubsub()
    await pubsub.subscribe(WORKSPACE_EVENTS_CHANNEL)
    try:
        while True:
            msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=poll_timeout)
            if msg and msg.get("type") == "message":
                raw_data = msg.get("data")
                if isinstance(raw_data, str):
                    try:
                        yield json.loads(raw_data)
                    except json.JSONDecodeError:
                        continue
            else:
                yield None
    finally:
        try:
            await pubsub.unsubscribe(WORKSPACE_EVENTS_CHANNEL)
            await pubsub.aclose()
        except Exception:  # noqa: BLE001
            pass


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
