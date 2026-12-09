"""LLM gateway: tham số riêng của Langfuse chỉ được tới client `langfuse.openai`."""

from __future__ import annotations

import inspect
import sys
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from openai.resources.chat.completions import AsyncCompletions

from app.infrastructure.llm_gateway import client as client_module

_TRACE_PARAMS = {
    "trace_id": "turn-1",
    "name": "agent_step_1",
    "parent_observation_id": "span-1",
}
_MESSAGES = [{"role": "user", "content": "hỏi"}]


async def _empty_stream():
    return
    yield


def _response(stream: bool) -> Any:
    if stream:
        return _empty_stream()
    choice = SimpleNamespace(
        message=SimpleNamespace(content="ok", tool_calls=None),
        finish_reason="stop",
        logprobs=None,
    )
    return SimpleNamespace(choices=[choice], usage=None, model="m")


def _use_telemetry(monkeypatch: pytest.MonkeyPatch, *, enabled: bool) -> None:
    monkeypatch.setattr(client_module, "get_telemetry", lambda: SimpleNamespace(enabled=enabled))


async def _call_chat_and_stream(gateway: client_module.OpenAICompatLLMGateway) -> None:
    result = await gateway.chat(_MESSAGES, temperature=0.0, **_TRACE_PARAMS)
    assert result.content == "ok"
    assert [chunk async for chunk in gateway.stream(_MESSAGES, **_TRACE_PARAMS)] == []


def _strict_gateway(
    monkeypatch: pytest.MonkeyPatch, calls: list[dict[str, Any]]
) -> client_module.OpenAICompatLLMGateway:
    """Gateway dùng client `openai` thường, `create` kiểm tra tham số theo chữ ký thật của SDK."""
    signature = inspect.signature(AsyncCompletions.create)

    async def create(**kwargs: Any) -> Any:
        signature.bind(None, **kwargs)  # TypeError nếu có tham số SDK không nhận
        calls.append(kwargs)
        return _response(kwargs.get("stream", False))

    gateway = client_module.OpenAICompatLLMGateway()
    monkeypatch.setattr(gateway._client.chat.completions, "create", create)
    return gateway


@pytest.mark.asyncio
async def test_plain_openai_client_does_not_receive_langfuse_params(
    monkeypatch: pytest.MonkeyPatch,
):
    _use_telemetry(monkeypatch, enabled=False)
    calls: list[dict[str, Any]] = []

    await _call_chat_and_stream(_strict_gateway(monkeypatch, calls))

    assert len(calls) == 2
    for kwargs in calls:
        assert not client_module._LANGFUSE_ONLY_PARAMS & kwargs.keys()
    assert calls[0]["temperature"] == 0.0


@pytest.mark.asyncio
async def test_langfuse_import_failure_falls_back_without_langfuse_params(
    monkeypatch: pytest.MonkeyPatch,
):
    _use_telemetry(monkeypatch, enabled=True)
    monkeypatch.setitem(sys.modules, "langfuse.openai", None)  # import -> ImportError
    calls: list[dict[str, Any]] = []

    await _call_chat_and_stream(_strict_gateway(monkeypatch, calls))

    assert len(calls) == 2
    for kwargs in calls:
        assert not client_module._LANGFUSE_ONLY_PARAMS & kwargs.keys()


@pytest.mark.asyncio
async def test_langfuse_client_keeps_trace_params(monkeypatch: pytest.MonkeyPatch):
    calls: list[dict[str, Any]] = []

    async def create(**kwargs: Any) -> Any:
        calls.append(kwargs)
        return _response(kwargs.get("stream", False))

    # Module giả: import `langfuse.openai` thật sẽ vá SDK `openai` cho cả phiên test
    fake_module = ModuleType("langfuse.openai")
    fake_module.AsyncOpenAI = lambda **_: SimpleNamespace(  # type: ignore[attr-defined]
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )
    monkeypatch.setitem(sys.modules, "langfuse.openai", fake_module)
    _use_telemetry(monkeypatch, enabled=True)

    await _call_chat_and_stream(client_module.OpenAICompatLLMGateway())

    assert len(calls) == 2
    for kwargs in calls:
        assert {key: kwargs.get(key) for key in _TRACE_PARAMS} == _TRACE_PARAMS
