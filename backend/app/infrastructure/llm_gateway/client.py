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

# Tham số riêng của drop-in `langfuse.openai`: wrapper tự tách ra trước khi gọi SDK, còn client
# `openai` thường sẽ ném TypeError (hoặc gửi `metadata` lên nhà cung cấp) nếu nhận chúng.
_LANGFUSE_ONLY_PARAMS: frozenset[str] = frozenset(
    {
        "name",
        "metadata",
        "trace_id",
        "parent_observation_id",
        "session_id",
        "user_id",
        "tags",
        "langfuse_prompt",
    }
)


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


def _make_openai_client(base_url: str, api_key: str, timeout: float) -> tuple[Any, bool]:
    """Trả về `(client, is_langfuse)`; `is_langfuse` cho biết client có hiểu tham số Langfuse."""
    is_langfuse = False
    if get_telemetry().enabled:
        try:
            from langfuse.openai import AsyncOpenAI  # type: ignore

            is_langfuse = True
        except Exception:
            logger.warning("langfuse_openai_import_failed", exc_info=True)
            from openai import AsyncOpenAI
    else:
        from openai import AsyncOpenAI
    # max_retries cao hơn mặc định (2): OpenRouter thỉnh thoảng trả 429 theo đợt, backoff của SDK tôn trọng Retry-After
    client = AsyncOpenAI(base_url=base_url, api_key=api_key, timeout=timeout, max_retries=6)
    return client, is_langfuse


class OpenAICompatLLMGateway:
    def __init__(self) -> None:
        s = get_settings()
        self._s = s
        self._client, self._is_langfuse = _make_openai_client(
            s.llm_base_url, s.llm_api_key or "EMPTY", s.llm_timeout_seconds
        )

    def _is_google_ai_studio(self) -> bool:
        return "generativelanguage.googleapis.com" in (self._s.llm_base_url or "").lower()

    def _params(self, params: dict[str, Any]) -> dict[str, Any]:
        s = self._s
        params = dict(params)
        enable_thinking = params.pop("enable_thinking", s.llm_enable_thinking)
        caller_extra_body = params.pop("extra_body", None)

        out: dict[str, Any] = {
            "model": params.pop("model", s.llm_model),
            "temperature": params.pop("temperature", s.llm_temperature),
            "top_p": params.pop("top_p", s.llm_top_p),
            "max_tokens": params.pop("max_tokens", s.llm_max_tokens),
        }

        extra_body: dict[str, Any] = dict(caller_extra_body) if isinstance(caller_extra_body, dict) else {}
        if self._is_google_ai_studio():
            # Endpoint OpenAI-compatible của Google AI Studio từ chối (HTTP 400) các trường đặc thù
            # của vLLM/OpenRouter như chat_template_kwargs, reasoning, logprobs/top_logprobs.
            extra_body.pop("chat_template_kwargs", None)
            extra_body.pop("reasoning", None)
            params.pop("logprobs", None)
            params.pop("top_logprobs", None)
        elif enable_thinking is not None:
            # Qwen3: bật/tắt chế độ thinking qua chat template của vLLM / OpenRouter
            ct_kwargs = dict(extra_body.get("chat_template_kwargs") or {})
            ct_kwargs["enable_thinking"] = enable_thinking
            extra_body["chat_template_kwargs"] = ct_kwargs

        if extra_body:
            out["extra_body"] = extra_body

        if not self._is_langfuse:
            for key in _LANGFUSE_ONLY_PARAMS:
                params.pop(key, None)

        out.update(params)  # logprobs, top_logprobs, tham số khác (+ trace_id, name... khi bật Langfuse)
        return out

    @staticmethod
    def _extract_cached_tokens(usage: Any) -> int:
        if usage is None:
            return 0
        details = getattr(usage, "prompt_tokens_details", None)
        if details is not None:
            if isinstance(details, dict):
                return int(details.get("cached_tokens", 0) or 0)
            cached = getattr(details, "cached_tokens", 0)
            if cached:
                return int(cached)
        return int(getattr(usage, "cached_tokens", 0) or 0)

    @staticmethod
    def _extract_logprobs(choice: Any) -> dict[str, Any] | None:
        raw_lp = getattr(choice, "logprobs", None)
        if raw_lp is None:
            return None
        if isinstance(raw_lp, dict):
            return raw_lp
        if hasattr(raw_lp, "model_dump"):
            try:
                dumped = raw_lp.model_dump()
                if isinstance(dumped, dict):
                    return dumped
            except Exception:  # pragma: no cover
                pass
        content_items = getattr(raw_lp, "content", None)
        if content_items is None:
            return None
        parsed_content: list[dict[str, Any]] = []
        for item in content_items:
            if isinstance(item, dict):
                parsed_content.append(item)
                continue
            top_list: list[dict[str, Any]] = []
            for top in getattr(item, "top_logprobs", None) or []:
                if isinstance(top, dict):
                    top_list.append(top)
                else:
                    top_list.append(
                        {
                            "token": getattr(top, "token", ""),
                            "logprob": getattr(top, "logprob", None),
                        }
                    )
            parsed_content.append(
                {
                    "token": getattr(item, "token", ""),
                    "logprob": getattr(item, "logprob", None),
                    "top_logprobs": top_list,
                }
            )
        return {"content": parsed_content}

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
                cached_tokens=self._extract_cached_tokens(usage),
            ),
            model=resp.model,
            logprobs=self._extract_logprobs(choice),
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
