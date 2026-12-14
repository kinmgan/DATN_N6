"""Lượt AI chạy nền: client ngắt SSE không huỷ run; chỉ `cancel_detached_run` mới huỷ."""

from __future__ import annotations

import asyncio

import pytest

from app.api.sse import (
    _runs,
    cancel_detached_run,
    start_detached_stream,
    subscribe_detached_run,
)


def _make_gen(state: dict):
    async def gen():
        try:
            yield {"type": "turn_started", "turn_id": "t1"}
            for i in range(5):
                await asyncio.sleep(0.05)
                yield {"type": "token", "delta": str(i)}
            state["finished"] = True
            yield {"type": "final"}
        except (asyncio.CancelledError, GeneratorExit):
            state["canceled"] = True
            raise

    return gen()


@pytest.mark.asyncio
async def test_client_disconnect_does_not_cancel_run():
    state: dict = {}
    first, rest = await start_detached_stream(_make_gen(state))
    assert first["type"] == "turn_started"

    # Client đọc một sự kiện rồi bỏ đi (mô phỏng rời trang)
    reader = asyncio.create_task(rest.__anext__())
    await reader
    await rest.aclose()

    await asyncio.sleep(0.6)
    assert state.get("finished") is True
    assert "canceled" not in state
    assert "t1" not in _runs


@pytest.mark.asyncio
async def test_explicit_cancel_stops_run():
    state: dict = {}
    await start_detached_stream(_make_gen(state))

    assert await cancel_detached_run("t1") is True
    assert state.get("canceled") is True
    assert "finished" not in state
    assert await cancel_detached_run("t1") is False


@pytest.mark.asyncio
async def test_error_before_first_event_is_raised():
    async def gen():
        raise ValueError("boom")
        yield {}  # pragma: no cover

    with pytest.raises(ValueError):
        await start_detached_stream(gen())


@pytest.mark.asyncio
async def test_reattach_replays_history_and_streams_remaining_events():
    gate = asyncio.Event()

    async def gen():
        yield {"type": "turn_started", "turn_id": "t-reattach"}
        yield {"type": "intent_decided", "intent": "INVESTIGATE", "confidence": 0.99}
        yield {"type": "step", "step": 0, "phase": "thinking_step_0", "message": "Bước 0"}
        yield {"type": "token", "delta": "Xin "}
        yield {"type": "token", "delta": "chào"}
        await gate.wait()
        yield {"type": "token", "delta": " bạn"}
        yield {"type": "final", "turn": {"turn_id": "t-reattach"}, "run_id": None, "termination": None}

    first, rest = await start_detached_stream(gen())
    assert first["type"] == "turn_started"

    # Client đầu đọc 2 sự kiện rồi ngắt kết nối (mô phỏng rời trang / F5)
    ev1 = await rest.__anext__()
    ev2 = await rest.__anext__()
    assert ev1["type"] == "intent_decided"
    assert ev2["type"] == "step"
    await rest.aclose()

    # Đợi _pump kịp gom cả 2 token "Xin " + "chào" trước khi mở gate
    await asyncio.sleep(0.05)

    # Client nối lại vào luồng đang chạy
    sub = subscribe_detached_run("t-reattach")
    assert sub is not None

    async def collect_all():
        items = []
        async for item in sub:
            items.append(item)
        return items

    collector = asyncio.create_task(collect_all())
    await asyncio.sleep(0.02)
    gate.set()
    collected = await collector

    types = [e["type"] for e in collected]
    assert types == ["turn_started", "intent_decided", "step", "token", "token", "final"]
    # Hai token đã phát trước lúc nối lại được gộp thành "Xin chào", cộng với token live " bạn"
    combined_text = "".join(e["delta"] for e in collected if e["type"] == "token")
    assert combined_text == "Xin chào bạn"

    # Sau khi kết thúc, _runs được dọn sạch và không thể subscribe nữa
    await asyncio.sleep(0.02)
    assert "t-reattach" not in _runs
    assert subscribe_detached_run("t-reattach") is None
