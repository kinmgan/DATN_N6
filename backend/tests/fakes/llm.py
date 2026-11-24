"""FakeLLMGateway phục vụ kiểm thử đơn vị và tích hợp cho Call 1 (Intent Gate) và Call 2 (Agent Loop Bước 0)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.infrastructure.llm_gateway.types import ChatChunk, ChatResult, ToolCall, Usage


@dataclass(slots=True)
class ScriptedStream:
    """Kịch bản phát từng mảnh `ChatChunk` cho Call 2 (hỗ trợ giả lập hủy hoặc lỗi giữa chừng)."""

    chunks: list[str] = field(default_factory=list)
    cancel_after_chunk: int | None = None
    error_after_chunk: Exception | None = None
    cached_tokens: int = 0

    @property
    def content(self) -> str:
        return "".join(self.chunks)


ScriptItem = ChatResult | ScriptedStream


class FakeLLMGateway:
    """Trả lần lượt các `ChatResult` hoặc `ScriptedStream` đã định sẵn (script).

    Hỗ trợ cấu hình kịch bản cho:
    - Call 1 (`IntentGateService.classify` qua `chat()`): nhãn Intent + `logprobs` + `cached_tokens`.
    - Call 2 (`AgentLoop.run` Bước 0 hoặc `chitchat` qua `stream()`): phát từng mảnh `ChatChunk`,
      hỗ trợ giả lập `asyncio.CancelledError` hoặc `Exception` giữa chừng khi đang stream.
    """

    def __init__(self, script: Sequence[ScriptItem] | None = None):
        self.script: list[ScriptItem] = list(script or [])
        self.calls: list[dict[str, Any]] = []

    @staticmethod
    def answer(
        text: str,
        *,
        logprobs: dict[str, Any] | None = None,
        cached_tokens: int = 0,
    ) -> ChatResult:
        return ChatResult(
            content=text,
            finish_reason="stop",
            usage=Usage(
                prompt_tokens=10,
                completion_tokens=max(1, len(text.split())),
                cached_tokens=cached_tokens,
            ),
            logprobs=logprobs,
        )

    @staticmethod
    def intent(
        label: str,
        *,
        logprob: float | None = -0.02,
        cached_tokens: int = 0,
    ) -> ChatResult:
        """Helper cấu hình nhanh kết quả Call 1 (Intent Gate) kèm `logprobs`."""
        logprobs = (
            {"content": [{"token": label, "logprob": logprob}]}
            if logprob is not None
            else None
        )
        return FakeLLMGateway.answer(
            label,
            logprobs=logprobs,
            cached_tokens=cached_tokens,
        )

    @staticmethod
    def stream_chunks(
        chunks: Sequence[str],
        *,
        cancel_after_chunk: int | None = None,
        error_after_chunk: Exception | None = None,
        cached_tokens: int = 0,
    ) -> ScriptedStream:
        """Helper cấu hình kịch bản Call 2 phát chính xác từng mảnh `ChatChunk`."""
        return ScriptedStream(
            chunks=list(chunks),
            cancel_after_chunk=cancel_after_chunk,
            error_after_chunk=error_after_chunk,
            cached_tokens=cached_tokens,
        )

    @staticmethod
    def tool_call(name: str, **arguments: Any) -> ChatResult:
        return FakeLLMGateway.tool_calls([(name, arguments)])

    @staticmethod
    def tool_calls(
        calls: Sequence[tuple[str, dict[str, Any]]],
        *,
        content: str = "",
        id_prefix: str = "call",
    ) -> ChatResult:
        """Helper cấu hình nhanh kết quả gọi song song nhiều tool trong cùng 1 lượt."""
        if not calls:
            raise ValueError("calls không được rỗng khi tạo ChatResult tool_calls.")
        return ChatResult(
            content=content,
            tool_calls=[
                ToolCall(id=f"{id_prefix}_{i}", name=name, arguments=dict(args))
                for i, (name, args) in enumerate(calls, start=1)
            ],
            finish_reason="tool_calls",
        )

    def _pop_next(self) -> ScriptItem:
        if not self.script:
            return ChatResult(content="")
        return self.script.pop(0)

    async def chat(
        self, messages: Sequence[dict[str, Any]], *, tools=None, **params: Any
    ) -> ChatResult:
        self.calls.append(
            {
                "method": "chat",
                "messages": [dict(m) for m in messages],
                "tools": tools,
                "params": params,
            }
        )
        item = self._pop_next()
        if isinstance(item, ScriptedStream):
            if item.error_after_chunk is not None:
                raise item.error_after_chunk
            if item.cancel_after_chunk is not None:
                raise asyncio.CancelledError()
            return FakeLLMGateway.answer(
                item.content, cached_tokens=item.cached_tokens
            )
        return item

    async def stream(
        self, messages: Sequence[dict[str, Any]], **params: Any
    ) -> AsyncIterator[ChatChunk]:
        self.calls.append(
            {
                "method": "stream",
                "messages": [dict(m) for m in messages],
                "tools": params.get("tools"),
                "params": params,
            }
        )
        item = self._pop_next()
        if isinstance(item, ScriptedStream):
            for idx, piece in enumerate(item.chunks, start=1):
                yield ChatChunk(delta=piece)
                if item.cancel_after_chunk is not None and idx >= item.cancel_after_chunk:
                    raise asyncio.CancelledError()
                if item.error_after_chunk is not None and idx >= len(item.chunks):
                    raise item.error_after_chunk
            if item.error_after_chunk is not None and not item.chunks:
                raise item.error_after_chunk
            if item.cancel_after_chunk == 0:
                raise asyncio.CancelledError()
            yield ChatChunk(finish_reason="stop")
            return

        for word in item.content.split():
            yield ChatChunk(delta=word + " ")
        yield ChatChunk(finish_reason="stop")

    async def ping(self) -> bool:
        return True
