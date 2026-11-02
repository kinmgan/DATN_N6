"""LLM gateway theo chuẩn OpenAI-compatible (OpenRouter, OpenAI, hoặc Remote GPU vLLM/Ollama/SGLang).
Đổi model/nhà cung cấp chỉ cần đổi cấu hình trong `.env` (NFR-005).

Logic điều tra chỉ phụ thuộc `LLMGateway` (Protocol) -> test dùng `FakeLLMGateway` (tests/fakes).
Khi Langfuse bật, dùng drop-in `langfuse.openai` để tự động ghi generation (token, latency).
"""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator, Sequence
from functools import lru_cache
from typing import Any, Protocol

from app.core.config import get_settings
from app.infrastructure.llm_gateway.types import ChatChunk, ChatResult, ToolCall, Usage
from app.infrastructure.observability import get_telemetry

logger = logging.getLogger(__name__)


class LLMGateway(Protocol):
    async def chat(
        self,
        messages: Sequence[dict[str, Any]],
        *,
        tools: Sequence[dict[str, Any]] | None = None,
        **params: Any,
    ) -> ChatResult: ...

    def stream(
        self, messages: Sequence[dict[str, Any]], **params: Any
    ) -> AsyncIterator[ChatChunk]: ...

    async def ping(self) -> bool: ...


def _make_openai_client(base_url: str, api_key: str, timeout: float):
    if get_telemetry().enabled:
        try:
            from langfuse.openai import AsyncOpenAI  # type: ignore
        except Exception:  # pragma: no cover
            from openai import AsyncOpenAI
    else:
        from openai import AsyncOpenAI
    return AsyncOpenAI(base_url=base_url, api_key=api_key, timeout=timeout)


class OpenAICompatLLMGateway:
    def __init__(self) -> None:
        s = get_settings()
        self._s = s
        self._client = _make_openai_client(
            s.llm_base_url, s.llm_api_key or "EMPTY", s.llm_timeout_seconds
        )

    def _params(self, params: dict[str, Any]) -> dict[str, Any]:
        s = self._s
        out: dict[str, Any] = {
            "model": params.pop("model", s.llm_model),
            "temperature": params.pop("temperature", s.llm_temperature),
            "top_p": params.pop("top_p", s.llm_top_p),
            "max_tokens": params.pop("max_tokens", s.llm_max_tokens),
        }
        if s.llm_enable_thinking is not None:
            # Qwen3: bật/tắt chế độ thinking qua chat template của vLLM
            out["extra_body"] = {"chat_template_kwargs": {"enable_thinking": s.llm_enable_thinking}}
        out.update(params)  # name=..., metadata=... (langfuse) và tham số khác
        return out

    async def chat(
        self,
        messages: Sequence[dict[str, Any]],
        *,
        tools: Sequence[dict[str, Any]] | None = None,
        **params: Any,
    ) -> ChatResult:
        kwargs = self._params(params)
        if tools:
            kwargs["tools"] = list(tools)
        resp = await self._client.chat.completions.create(messages=list(messages), **kwargs)
        choice = resp.choices[0]
        calls = []
        for tc in choice.message.tool_calls or []:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {"_raw": tc.function.arguments}
            calls.append(ToolCall(id=tc.id, name=tc.function.name, arguments=args))
        usage = resp.usage
        return ChatResult(
            content=choice.message.content or "",
            tool_calls=calls,
            finish_reason=choice.finish_reason,
            usage=Usage(
                prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
            ),
            model=resp.model,
        )

    async def stream(
        self, messages: Sequence[dict[str, Any]], **params: Any
    ) -> AsyncIterator[ChatChunk]:
        kwargs = self._params(params)
        resp = await self._client.chat.completions.create(messages=list(messages), stream=True, **kwargs)
        async for part in resp:
            if not part.choices:
                continue
            c = part.choices[0]
            yield ChatChunk(delta=c.delta.content or "", finish_reason=c.finish_reason)

    async def ping(self) -> bool:
        await self._client.models.list()
        return True


# Giữ alias tương thích ngược
VLLMGateway = OpenAICompatLLMGateway


@lru_cache
def get_llm_gateway() -> LLMGateway:
    return OpenAICompatLLMGateway()
