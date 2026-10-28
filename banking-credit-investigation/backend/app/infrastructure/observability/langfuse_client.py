"""Langfuse SDK - telemetry bất đồng bộ. Trả về None nếu tắt hoặc chưa cấu hình key."""
from functools import lru_cache

from langfuse import Langfuse

from app.core.config import settings


@lru_cache
def get_langfuse() -> Langfuse | None:
    if not (settings.langfuse_enabled and settings.langfuse_public_key and settings.langfuse_secret_key):
        return None
    return Langfuse(
        host=settings.langfuse_host,
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
    )


def flush_langfuse() -> None:
    client = get_langfuse()
    if client is not None:
        client.flush()
