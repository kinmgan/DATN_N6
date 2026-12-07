"""Khoá Redis cho một run đang chạy (AI-03): chống chạy trùng và nhận ra lượt hỏi bị treo.

Tiến trình đang chạy gia hạn khoá theo nhịp; API chết thì khoá tự hết hạn và lượt hỏi chạy tiếp được.
Redis lỗi thì lượt hỏi thường vẫn chạy, chỉ không chạy tiếp được.
"""

from __future__ import annotations

import asyncio
import logging
import uuid

from app.core.config import get_settings
from app.infrastructure.redis import get_redis

logger = logging.getLogger(__name__)

LOCK_TTL_SECONDS = 60
_HEARTBEAT_SECONDS = 15.0
_REDIS_TIMEOUT_SECONDS = 1.0
_KEY_PREFIX = "agent:lock:"
# Chỉ gia hạn / xoá khi khoá vẫn là của mình
_EXTEND_SCRIPT = (
    "if redis.call('get', KEYS[1]) == ARGV[1] then "
    "return redis.call('expire', KEYS[1], ARGV[2]) else return 0 end"
)
_RELEASE_SCRIPT = (
    "if redis.call('get', KEYS[1]) == ARGV[1] then "
    "return redis.call('del', KEYS[1]) else return 0 end"
)


def _enabled() -> bool:
    return get_settings().agent_checkpoint_ttl_seconds > 0


class RunLock:
    def __init__(self, run_id: uuid.UUID, token: str) -> None:
        self.run_id = run_id
        self.key = f"{_KEY_PREFIX}{run_id}"
        self.token = token
        self._heartbeat: asyncio.Task[None] | None = None

    def start_heartbeat(self) -> None:
        if self._heartbeat is None:
            self._heartbeat = asyncio.create_task(self._beat())

    async def _beat(self) -> None:
        while True:
            await asyncio.sleep(_HEARTBEAT_SECONDS)
            await self._eval(_EXTEND_SCRIPT, LOCK_TTL_SECONDS)

    async def release(self) -> None:
        if self._heartbeat is not None:
            self._heartbeat.cancel()
            self._heartbeat = None
        await self._eval(_RELEASE_SCRIPT)

    async def _eval(self, script: str, *args: int) -> None:
        try:
            await asyncio.wait_for(
                get_redis().eval(script, 1, self.key, self.token, *args),
                timeout=_REDIS_TIMEOUT_SECONDS,
            )
        except Exception as exc:  # noqa: BLE001 - khoá tự hết hạn
            logger.warning(
                "agent_run_lock_update_failed",
                extra={"run_id": str(self.run_id), "error": type(exc).__name__},
            )


async def acquire_run_lock(run_id: uuid.UUID) -> RunLock | None:
    """Trả `None` nếu run đang được giữ khoá, hoặc không dùng được Redis."""
    if not _enabled():
        return None
    lock = RunLock(run_id, uuid.uuid4().hex)
    try:
        ok = await asyncio.wait_for(
            get_redis().set(lock.key, lock.token, nx=True, ex=LOCK_TTL_SECONDS),
            timeout=_REDIS_TIMEOUT_SECONDS,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "agent_run_lock_acquire_failed",
            extra={"run_id": str(run_id), "error": type(exc).__name__},
        )
        return None
    return lock if ok else None


async def is_run_locked(run_id: uuid.UUID) -> bool:
    """Không đọc được Redis thì coi như đang chạy (không mời người dùng chạy tiếp)."""
    if not _enabled():
        return True
    try:
        value = await asyncio.wait_for(
            get_redis().get(f"{_KEY_PREFIX}{run_id}"), timeout=_REDIS_TIMEOUT_SECONDS
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "agent_run_lock_lookup_failed",
            extra={"run_id": str(run_id), "error": type(exc).__name__},
        )
        return True
    return value is not None
