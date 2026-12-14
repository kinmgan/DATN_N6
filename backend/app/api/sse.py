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


class _DetachedRun:
    """Trạng thái một lượt AI đang chạy nền: giữ lịch sử sự kiện để client nối lại SSE sau khi rời trang/F5."""

    __slots__ = ("done", "history", "key", "subscribers", "task")

    def __init__(self, initial_queue: asyncio.Queue[Any]) -> None:
        self.key: str | None = None
        self.task: asyncio.Task[None] | None = None
        self.history: list[dict[str, Any]] = []
        self.subscribers: set[asyncio.Queue[Any]] = {initial_queue}
        self.done: bool = False

    def record_event(self, ev: dict[str, Any]) -> None:
        # Gộp các frame token liên tiếp trong bộ nhớ đệm để tiết kiệm RAM khi phát lại
        if (
            ev.get("type") == "token"
            and self.history
            and self.history[-1].get("type") == "token"
        ):
            prev_delta = str(self.history[-1].get("delta", ""))
            new_delta = str(ev.get("delta", ""))
            self.history[-1] = {**self.history[-1], "delta": prev_delta + new_delta}
        else:
            self.history.append(ev)

    def broadcast(self, item: Any) -> None:
        for q in list(self.subscribers):
            q.put_nowait(item)


_runs: dict[str, _DetachedRun] = {}
_tasks: set[asyncio.Task[None]] = set()


async def _pump(
    gen: AsyncGenerator[dict[str, Any], None],
    run: _DetachedRun,
) -> None:
    try:
        async for ev in gen:
            turn_id = ev.get("turn_id") if isinstance(ev, dict) else None
            if turn_id and run.key is None:
                run.key = str(turn_id)
                _runs[run.key] = run
            if isinstance(ev, dict):
                run.record_event(ev)
            run.broadcast(ev)
    except asyncio.CancelledError:
        run.done = True
        run.broadcast(_END)
        raise
    except BaseException as exc:  # noqa: BLE001 - chuyển lỗi sang phía đọc (vd. 404/409 trước event đầu)
        run.done = True
        run.broadcast(exc)
    else:
        run.done = True
        run.broadcast(_END)
    finally:
        run.done = True
        with anyio.CancelScope(shield=True):
            await gen.aclose()
        if run.key is not None:
            _runs.pop(run.key, None)
        run.subscribers.clear()


async def start_detached_stream(
    gen: AsyncGenerator[dict[str, Any], None],
) -> tuple[dict[str, Any], AsyncIterator[dict[str, Any]]]:
    """Chạy `gen` trong task nền, trả (sự kiện đầu, iterator các sự kiện còn lại).

    Lỗi kiểm tra trước sự kiện đầu (NotFound/Conflict...) được ném lại ở đây để API trả đúng mã HTTP.
    """
    queue: asyncio.Queue[Any] = asyncio.Queue()
    run = _DetachedRun(queue)
    task = asyncio.create_task(_pump(gen, run))
    run.task = task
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

    try:
        first = await _next()
    except BaseException:
        run.subscribers.discard(queue)
        raise

    if first is None:
        run.subscribers.discard(queue)
        raise RuntimeError("Luồng sự kiện kết thúc trước khi có sự kiện đầu tiên")

    async def rest() -> AsyncIterator[dict[str, Any]]:
        try:
            while True:
                ev = await _next()
                if ev is None:
                    return
                yield ev
        finally:
            run.subscribers.discard(queue)

    return first, rest()


def detached_sse_response(first: dict[str, Any], rest: AsyncIterator[dict[str, Any]]) -> StreamingResponse:
    async def events() -> AsyncIterator[str]:
        yield sse_event(first["type"], first)
        async for ev in rest:
            yield sse_event(ev["type"], ev)

    return sse_response(events())


def subscribe_detached_run(turn_id: str | Any) -> AsyncIterator[dict[str, Any]] | None:
    """Nối lại vào luồng sự kiện của một lượt đang chạy: phát lại lịch sử đã qua rồi stream trực tiếp."""
    run = _runs.get(str(turn_id))
    if run is None or run.done or run.task is None or run.task.done():
        return None

    # Chụp nhanh lịch sử và đăng ký subscriber trong cùng một bước đồng bộ trên event loop
    # để không bỏ sót cũng không nhân đôi bất kỳ sự kiện nào.
    replay = list(run.history)
    queue: asyncio.Queue[Any] = asyncio.Queue()
    run.subscribers.add(queue)

    async def stream() -> AsyncIterator[dict[str, Any]]:
        try:
            for ev in replay:
                yield ev
            while True:
                item = await queue.get()
                if item is _END:
                    return
                if isinstance(item, BaseException):
                    yield {
                        "type": "error",
                        "message": "Lỗi hệ thống trong quá trình xử lý câu hỏi",
                    }
                    return
                yield item
        finally:
            run.subscribers.discard(queue)

    return stream()


async def cancel_detached_run(turn_id: str | Any) -> bool:
    """Huỷ task nền của lượt (nếu còn chạy trong tiến trình này) và chờ nó dọn xong."""
    run = _runs.get(str(turn_id))
    task = run.task if run is not None else None
    if task is None or task.done():
        return False
    task.cancel()
    with anyio.CancelScope(shield=True):
        try:
            await asyncio.wait({task}, timeout=15)
        except Exception:  # noqa: BLE001
            logger.warning("cancel_detached_run_wait_failed", exc_info=True)
    return True
