"""LLM gateway: đo mốc thời gian (TTFT / first text / last text) khi stream, gom tool_calls và usage."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.infrastructure.llm_gateway import client as client_module
from app.infrastructure.llm_gateway.types import CallTiming

_MESSAGES = [{"role": "user", "content": "hỏi"}]


def _delta(content=None, reasoning=None, tool_calls=None):
    return SimpleNamespace(content=content, reasoning=reasoning, reasoning_content=None, tool_calls=tool_calls)


def _chunk(delta=None, finish=None, usage=None, model="m"):
    choices = [SimpleNamespace(delta=delta, finish_reason=finish, logprobs=None)] if delta is not None else []
    return SimpleNamespace(choices=choices, usage=usage, model=model)


def _tool_delta(index, id=None, name=None, args=None):
    return SimpleNamespace(index=index, id=id, function=SimpleNamespace(name=name, arguments=args))


_USAGE = SimpleNamespace(
    prompt_tokens=11, completion_tokens=7, prompt_tokens_details=SimpleNamespace(cached_tokens=3)
)


class _Clock:
    """`time.perf_counter` giả: mỗi lần gọi tăng 1 giây -> mốc xác định."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        self.now += 1.0
        return self.now


def _gateway(monkeypatch: pytest.MonkeyPatch, chunks: list[Any], calls: list[dict[str, Any]], *, timing=True):
    monkeypatch.setattr(client_module, "get_telemetry", lambda: SimpleNamespace(enabled=False))
    monkeypatch.setattr(client_module.time, "perf_counter", _Clock())

    async def agen():
        for c in chunks:
            yield c

    async def create(**kwargs: Any) -> Any:
        calls.append(kwargs)
        if kwargs.get("stream"):
            return agen()
        choice = SimpleNamespace(
            message=SimpleNamespace(content="không stream", tool_calls=None), finish_reason="stop", logprobs=None
        )
        return SimpleNamespace(choices=[choice], usage=_USAGE, model="m")

    gw = client_module.OpenAICompatLLMGateway()
    monkeypatch.setattr(gw._s, "llm_timing_enabled", timing, raising=False)
    monkeypatch.setattr(gw._client.chat.completions, "create", create)
    return gw


@pytest.mark.asyncio
async def test_chat_streamed_records_marks_and_aggregates(monkeypatch: pytest.MonkeyPatch):
    chunks = [
        _chunk(_delta(reasoning="nghĩ")),
        _chunk(_delta(reasoning="tiếp")),
        _chunk(_delta(content="Xin ")),
        _chunk(_delta(content="chào"), finish="stop"),
        _chunk(usage=_USAGE),
    ]
    calls: list[dict[str, Any]] = []
    gw = _gateway(monkeypatch, chunks, calls)
    sink: list[CallTiming] = []

    res = await gw.chat(_MESSAGES, timing_sink=sink)

    assert calls[0]["stream"] is True and calls[0]["stream_options"] == {"include_usage": True}
    assert "timing_sink" not in calls[0]  # không rò sang tham số gửi lên nhà cung cấp
    assert res.content == "Xin chào" and res.finish_reason == "stop"
    assert (res.usage.prompt_tokens, res.usage.completion_tokens, res.usage.cached_tokens) == (11, 7, 3)
    [t] = sink
    # perf_counter giả: started=1, chunk1=2, chunk2=3, chunk3=4, chunk4=5, usage chunk=6, ended=7
    assert (t.started, t.first_token, t.first_text, t.last_text, t.ended) == (1.0, 2.0, 4.0, 5.0, 7.0)


@pytest.mark.asyncio
async def test_chat_streamed_assembles_tool_calls_from_deltas(monkeypatch: pytest.MonkeyPatch):
    chunks = [
        _chunk(_delta(reasoning="cần tool")),
        _chunk(_delta(tool_calls=[_tool_delta(0, id="call_a", name="get_revenue", args='{"ye')])),
        _chunk(_delta(tool_calls=[_tool_delta(0, args='ar": 2023}')])),
        _chunk(_delta(tool_calls=[_tool_delta(1, id="call_b", name="other", args="{}")]), finish="tool_calls"),
        _chunk(usage=_USAGE),
    ]
    gw = _gateway(monkeypatch, chunks, [])
    sink: list[CallTiming] = []

    res = await gw.chat(_MESSAGES, tools=[{"type": "function"}], timing_sink=sink)

    assert [(c.id, c.name, c.arguments) for c in res.tool_calls] == [
        ("call_a", "get_revenue", {"year": 2023}),
        ("call_b", "other", {}),
    ]
    assert res.finish_reason == "tool_calls" and res.content == ""
    assert sink[0].first_token is not None and sink[0].first_text is None  # chỉ gọi tool, không có chữ


@pytest.mark.asyncio
async def test_chat_without_sink_or_with_flag_off_uses_plain_path(monkeypatch: pytest.MonkeyPatch):
    calls: list[dict[str, Any]] = []
    gw = _gateway(monkeypatch, [], calls)
    res = await gw.chat(_MESSAGES)  # không timing_sink
    assert res.content == "không stream" and "stream" not in calls[-1]

    gw_off = _gateway(monkeypatch, [], calls, timing=False)
    sink: list[CallTiming] = []
    res = await gw_off.chat(_MESSAGES, timing_sink=sink)  # cờ tắt -> đường cũ, không đo
    assert res.content == "không stream" and sink == [] and "stream" not in calls[-1]


@pytest.mark.asyncio
async def test_stream_marks_reasoning_and_hides_its_text(monkeypatch: pytest.MonkeyPatch):
    chunks = [
        _chunk(_delta(reasoning="bí mật")),
        _chunk(_delta(content="Chào")),
        _chunk(_delta(content=" bạn"), finish="stop"),
    ]
    gw = _gateway(monkeypatch, chunks, [])
    sink: list[CallTiming] = []

    out = [c async for c in gw.stream(_MESSAGES, timing_sink=sink)]

    assert [(c.kind, c.delta) for c in out] == [("reasoning", ""), ("content", "Chào"), ("content", " bạn")]
    [t] = sink
    # started=1, reasoning=2, "Chào"=3, " bạn"=4, ended=5
    assert (t.first_token, t.first_text, t.last_text, t.ended) == (2.0, 3.0, 4.0, 5.0)
