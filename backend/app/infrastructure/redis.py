"""Redis: connection pool dùng chung + pool ARQ để enqueue task."""

from __future__ import annotations

import json
import logging
import uuid
from collections.abc import AsyncIterator, Iterable
from functools import lru_cache
from typing import TYPE_CHECKING, Any

from arq import create_pool
from arq.connections import ArqRedis, RedisSettings
from redis.asyncio import Redis

from app.core.config import get_settings

if TYPE_CHECKING:
    from app.workers.schemas import BaseJobPayload

logger = logging.getLogger(__name__)

WORKSPACE_EVENTS_CHANNEL = "credit:workspace_events"
DOC_ERROR_KEY_PREFIX = "credit:doc_error:"
WS_SYNC_STATE_KEY_PREFIX = "credit:ws_sync:"
INGEST_HEARTBEAT_KEY_PREFIX = "credit:ingest_hb:"
ARQ_RESULT_KEY_PREFIX = "arq:result:"
DEFAULT_STATE_TTL = 86400  # 24 giờ
DEFAULT_INGEST_HEARTBEAT_TTL = 360  # 6 phút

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


async def clear_arq_job_result(job_id: str) -> None:
    """Xóa kết quả lưu tạm `arq:result:<job_id>` của lần chạy trước để ARQ cho phép enqueue lại cùng `job_id`."""
    if not job_id:
        return
    try:
        await get_redis().delete(f"{ARQ_RESULT_KEY_PREFIX}{job_id}")
    except Exception:  # noqa: BLE001
        pass


async def touch_ingest_heartbeat(
    content_id: uuid.UUID | str,
    detail: str = "queued",
    ttl: int = DEFAULT_INGEST_HEARTBEAT_TTL,
) -> None:
    """Gia hạn heartbeat xử lý tài liệu trên Redis để `reap_stuck_ingests` biết tài liệu đang được điều phối."""
    try:
        await get_redis().set(f"{INGEST_HEARTBEAT_KEY_PREFIX}{content_id}", detail, ex=ttl)
    except Exception:  # noqa: BLE001
        pass


async def enqueue_job_payload(payload: BaseJobPayload, *, job_id: str | None = None):
    """Đẩy gói tin chuẩn hóa (Pydantic schema) cho ARQ worker."""
    resolved_job_id = job_id if job_id is not None else payload.build_job_id()
    if resolved_job_id and payload.should_replace_result():
        await clear_arq_job_result(resolved_job_id)
    return await enqueue_task(
        payload.task_name.value,
        payload.to_transport_dict(),
        job_id=resolved_job_id,
    )


async def publish_workspace_event(event: dict[str, Any]) -> None:
    """Phát sự kiện realtime (예: workspace_ready, workspace_progress, workspace_failed) qua Redis Pub/Sub."""
    try:
        payload = json.dumps(event, default=str)
        await get_redis().publish(WORKSPACE_EVENTS_CHANNEL, payload)
    except Exception as e:  # noqa: BLE001
        logger.warning("publish_workspace_event_failed", extra={"error": str(e), "event": event})


async def set_document_error(doc_or_content_id: uuid.UUID | str, error_message: str, ttl: int = DEFAULT_STATE_TTL) -> None:
    """Lưu thông báo lỗi xử lý của tài liệu (theo content_id hoặc doc_id) trên Redis kèm TTL."""
    try:
        key = f"{DOC_ERROR_KEY_PREFIX}{doc_or_content_id}"
        await get_redis().set(key, (error_message or "Lỗi xử lý tài liệu")[:500], ex=ttl)
    except Exception:  # noqa: BLE001
        pass


async def clear_document_error(doc_or_content_id: uuid.UUID | str) -> None:
    """Xóa lỗi xử lý tài liệu khi chạy lại thành công."""
    try:
        key = f"{DOC_ERROR_KEY_PREFIX}{doc_or_content_id}"
        await get_redis().delete(key)
    except Exception:  # noqa: BLE001
        pass


async def get_document_errors(ids: Iterable[uuid.UUID | str]) -> dict[str, str]:
    """Đọc hàng loạt thông báo lỗi của các content_id / doc_id từ Redis."""
    str_ids = [str(i) for i in ids if i]
    if not str_ids:
        return {}
    try:
        keys = [f"{DOC_ERROR_KEY_PREFIX}{i}" for i in str_ids]
        vals = await get_redis().mget(keys)
        return {sid: val for sid, val in zip(str_ids, vals, strict=False) if isinstance(val, str) and val}
    except Exception:  # noqa: BLE001
        return {}


async def set_workspace_sync_state(
    workspace_id: uuid.UUID | str,
    state: dict[str, Any],
    ttl: int = DEFAULT_STATE_TTL,
) -> None:
    """Lưu trạng thái tiến trình / thông báo lỗi tổng thể của Workspace trên Redis."""
    try:
        key = f"{WS_SYNC_STATE_KEY_PREFIX}{workspace_id}"
        await get_redis().set(key, json.dumps(state, default=str), ex=ttl)
    except Exception:  # noqa: BLE001
        pass


async def get_workspace_sync_state(workspace_id: uuid.UUID | str) -> dict[str, Any] | None:
    """Đọc trạng thái tiến trình / lỗi của Workspace từ Redis."""
    try:
        key = f"{WS_SYNC_STATE_KEY_PREFIX}{workspace_id}"
        raw = await get_redis().get(key)
        if isinstance(raw, str) and raw:
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
    except Exception:  # noqa: BLE001
        pass
    return None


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
