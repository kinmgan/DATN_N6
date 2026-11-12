"""Fake cho test: LLM, embedder, storage trong bộ nhớ. Dùng thay cho hạ tầng thật."""

from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator, Sequence
from typing import Any

from app.infrastructure.llm_gateway.types import ChatChunk, ChatResult, ToolCall


class FakeLLMGateway:
    """Trả lần lượt các `ChatResult` đã định sẵn (script). Hết kịch bản -> trả câu rỗng."""

    def __init__(self, script: list[ChatResult] | None = None):
        self.script = list(script or [])
        self.calls: list[dict[str, Any]] = []

    @staticmethod
    def answer(
        text: str,
        *,
        logprobs: dict[str, Any] | None = None,
        cached_tokens: int = 0,
    ) -> ChatResult:
        from app.infrastructure.llm_gateway.types import Usage

        return ChatResult(
            content=text,
            finish_reason="stop",
            usage=Usage(prompt_tokens=10, completion_tokens=1, cached_tokens=cached_tokens),
            logprobs=logprobs,
        )

    @staticmethod
    def tool_call(name: str, **arguments: Any) -> ChatResult:
        return ChatResult(content="", tool_calls=[ToolCall(id="call_1", name=name, arguments=arguments)], finish_reason="tool_calls")

    async def chat(self, messages: Sequence[dict[str, Any]], *, tools=None, **params: Any) -> ChatResult:
        self.calls.append({"messages": list(messages), "tools": tools, "params": params})
        return self.script.pop(0) if self.script else ChatResult(content="")

    async def stream(self, messages: Sequence[dict[str, Any]], **params: Any) -> AsyncIterator[ChatChunk]:
        res = await self.chat(messages, **params)
        for word in res.content.split():
            yield ChatChunk(delta=word + " ")
        yield ChatChunk(finish_reason="stop")

    async def ping(self) -> bool:
        return True


class FakeEmbedder:
    """Vector 1024 chiều xác định theo nội dung (cùng văn bản -> cùng vector)."""

    model_name = "fake-embedder"
    dim = 1024

    async def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for t in texts:
            seed = hashlib.sha256(t.encode()).digest()
            out.append([(seed[i % len(seed)] - 127.5) / 127.5 for i in range(self.dim)])
        return out


class InMemoryStorage:
    """Thay StorageClient: lưu trong dict."""

    bucket = "test"

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    async def put_object(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        self.objects[key] = data
        return f"s3://{self.bucket}/{key}"

    async def get_object(self, uri_or_key: str) -> bytes:
        return self.objects[uri_or_key.removeprefix(f"s3://{self.bucket}/")]

    async def exists(self, uri_or_key: str) -> bool:
        return uri_or_key.removeprefix(f"s3://{self.bucket}/") in self.objects

    async def presigned_get_url(self, uri_or_key: str, **_: Any) -> str:
        return f"http://storage.test/{uri_or_key}"

    async def ensure_bucket(self) -> None: ...

    async def ping(self) -> bool:
        return True
