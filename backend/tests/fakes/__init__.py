"""Fake cho test: LLM, embedder, storage trong bộ nhớ. Dùng thay cho hạ tầng thật."""

from __future__ import annotations

import hashlib
from typing import Any

from tests.fakes.llm import FakeLLMGateway, ScriptedStream

__all__ = ["FakeEmbedder", "FakeLLMGateway", "InMemoryStorage", "ScriptedStream"]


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
