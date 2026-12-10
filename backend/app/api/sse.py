"""Helper Server-Sent Events. Nginx đã tắt proxy_buffering; thêm X-Accel-Buffering để chắc chắn."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncGenerator, AsyncIterator
from typing import Any

import anyio
from fastapi.responses import StreamingResponse

logger = logging.getLogger(__name__)


def sse_event(event: str, data: Any) -> str:
    payload = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, default=str)
    return f"event: {event}\ndata: {payload}\n\n"


def sse_response(events: AsyncIterator[str]) -> StreamingResponse:
    return StreamingResponse(
        events,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


# ---------------------------------------------------------------------------
# Chạy lượt AI tách khỏi kết nối SSE
#
# Trước đây generator của lượt hỏi chạy ngay trong request: client rời trang → kết nối đóng →
# generator nhận CancelledError/GeneratorExit → lượt bị đánh dấu CANCELED. Giờ generator chạy trong
# một task nền; handler SSE chỉ đọc sự kiện từ queue. Ngắt kết nối chỉ dừng việc đọc, còn việc
# huỷ lượt chỉ xảy ra khi người dùng bấm Dừng (gọi `cancel_detached_run`).
# ---------------------------------------------------------------------------

_END = object()
_runs: dict[str, asyncio.Task[None]] = {}
_tasks: set[asyncio.Task[None]] = set()


async def _pump(
    gen: AsyncGenerator[dict[str, Any], None],
    queue: asyncio.Queue[Any],
    key_holder: dict[str, str],
) -> None:
    try:
        async for ev in gen:
            turn_id = ev.get("turn_id") if isinstance(ev, dict) else None
            if turn_id and "key" not in key_holder:
                key_holder["key"] = str(turn_id)
                _runs[key_holder["key"]] = asyncio.current_task()  # type: ignore[assignment]
            queue.put_nowait(ev)
    except asyncio.CancelledError:
        queue.put_nowait(_END)
        raise
    except BaseException as exc:  # noqa: BLE001 - chuyển lỗi sang phía đọc (vd. 404/409 trước event đầu)
        queue.put_nowait(exc)
    else:
        queue.put_nowait(_END)
    finally:
        with anyio.CancelScope(shield=True):
            await gen.aclose()
        if "key" in key_holder:
            _runs.pop(key_holder["key"], None)


async def start_detached_stream(
    gen: AsyncGenerator[dict[str, Any], None],
) -> tuple[dict[str, Any], AsyncIterator[dict[str, Any]]]:
    """Chạy `gen` trong task nền, trả (sự kiện đầu, iterator các sự kiện còn lại).

    Lỗi kiểm tra trước sự kiện đầu (NotFound/Conflict...) được ném lại ở đây để API trả đúng mã HTTP.
    """
    queue: asyncio.Queue[Any] = asyncio.Queue()
    key_holder: dict[str, str] = {}
    task = asyncio.create_task(_pump(gen, queue, key_holder))
    # Giữ tham chiếu mạnh tới task cho tới khi xong (asyncio chỉ giữ weak ref)
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)

    async def _next() -> dict[str, Any] | None:
        item = await queue.get()
        if item is _END:
            return None
        if isinstance(item, BaseException):
            raise item
        return item

    first = await _next()
    if first is None:
        raise RuntimeError("Luồng sự kiện kết thúc trước khi có sự kiện đầu tiên")

    async def rest() -> AsyncIterator[dict[str, Any]]:
        while True:
            ev = await _next()
            if ev is None:
                return
            yield ev

    return first, rest()


def detached_sse_response(first: dict[str, Any], rest: AsyncIterator[dict[str, Any]]) -> StreamingResponse:
    async def events() -> AsyncIterator[str]:
        yield sse_event(first["type"], first)
        async for ev in rest:
            yield sse_event(ev["type"], ev)

    return sse_response(events())


async def cancel_detached_run(turn_id: str | Any) -> bool:
    """Huỷ task nền của lượt (nếu còn chạy trong tiến trình này) và chờ nó dọn xong."""
    task = _runs.get(str(turn_id))
    if task is None or task.done():
        return False
    task.cancel()
    with anyio.CancelScope(shield=True):
        try:
            await asyncio.wait({task}, timeout=15)
        except Exception:  # noqa: BLE001
            logger.warning("cancel_detached_run_wait_failed", exc_info=True)
    return True
