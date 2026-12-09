"""Lượt AI chạy nền: client ngắt SSE không huỷ run; chỉ `cancel_detached_run` mới huỷ."""

from __future__ import annotations

import asyncio

import pytest

from app.api.sse import _runs, cancel_detached_run, start_detached_stream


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
