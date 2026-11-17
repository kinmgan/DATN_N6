"""Embedding qua endpoint OpenAI-compatible (mặc định Qwen3-Embedding-0.6B, 1024 chiều)."""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Protocol

from app.core.config import get_settings


def _truncate_and_normalize(vec: list[float], dim: int) -> list[float]:
    sliced = vec[:dim]
    norm = math.sqrt(sum(x * x for x in sliced))
    if norm > 0:
        return [x / norm for x in sliced]
    return sliced


class Embedder(Protocol):
    model_name: str
    dim: int

    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class OpenAICompatEmbedder:
    def __init__(self) -> None:
        from openai import AsyncOpenAI

        s = get_settings()
        self._client = AsyncOpenAI(
            base_url=s.embedding_base_url, api_key=s.embedding_api_key or "EMPTY", timeout=60
        )
        self.model_name = s.embedding_model
        self.dim = s.embedding_dim
        self._batch = s.embedding_batch_size

    async def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), self._batch):
            resp = await self._client.embeddings.create(
                model=self.model_name,
                input=texts[i : i + self._batch],
                dimensions=self.dim,
            )
            vecs = [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]
            if vecs:
                actual_dim = len(vecs[0])
                if actual_dim < self.dim:
                    raise ValueError(
                        f"Embedding trả về {actual_dim} chiều, cấu hình/DB cần {self.dim} "
                        "(document_chunks.embedding = vector(1024))."
                    )
                if actual_dim > self.dim:
                    vecs = [_truncate_and_normalize(v, self.dim) for v in vecs]
            out.extend(vecs)
        return out


@lru_cache
def get_embedder() -> Embedder:
    return OpenAICompatEmbedder()
