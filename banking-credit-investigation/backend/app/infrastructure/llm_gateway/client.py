"""Client LLM theo OpenAI spec (vLLM / OpenAI / Ollama...). Chỉ khởi tạo kết nối; prompt/loop do module investigation."""
from functools import lru_cache

from openai import AsyncOpenAI

from app.core.config import settings


@lru_cache
def get_llm_client() -> AsyncOpenAI:
    return AsyncOpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        timeout=settings.llm_timeout_seconds,
    )


@lru_cache
def get_embedding_client() -> AsyncOpenAI:
    return AsyncOpenAI(
        base_url=settings.embedding_base_url,
        api_key=settings.embedding_api_key,
        timeout=settings.llm_timeout_seconds,
    )
