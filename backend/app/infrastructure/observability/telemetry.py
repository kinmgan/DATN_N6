"""Langfuse SDK (v2, khớp Langfuse server v2 chỉ cần Postgres) - telemetry bất đồng bộ.

Khi `LANGFUSE_ENABLED=false` hoặc thiếu key, mọi lời gọi trở thành no-op nên code nghiệp vụ
không cần kiểm tra. Ví dụ:

    t = get_telemetry()
    trace = t.trace("investigation", user_id=str(user.user_id), session_id=str(thread_id))
    span = trace.span(name="tool:search_knowledge", input={"q": q})
    ...
    span.end(output=result)
"""

from __future__ import annotations

import logging
import os
from functools import lru_cache
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class _Noop:
    """Đối tượng nuốt mọi lời gọi (thay trace/span/generation khi tắt Langfuse)."""

    def __init__(self, *, id: str | None = None) -> None:
        self.id = id

    def __getattr__(self, _name: str) -> _Noop:
        return self

    def __call__(self, *a: Any, **k: Any) -> _Noop:
        if "id" in k and k["id"] is not None:
            return _Noop(id=str(k["id"]))
        return self

    def __enter__(self) -> _Noop:
        return self

    def __exit__(self, *exc: Any) -> bool:
        return False


class Telemetry:
    def __init__(self) -> None:
        s = get_settings()
        self.enabled = bool(s.langfuse_enabled and s.langfuse_public_key and s.langfuse_secret_key)
        self._client: Any = None
        if not self.enabled:
            return
        # `langfuse.openai` và SDK đọc cấu hình từ env.
        os.environ.setdefault("LANGFUSE_HOST", s.langfuse_host)
        os.environ.setdefault("LANGFUSE_PUBLIC_KEY", s.langfuse_public_key)
        os.environ.setdefault("LANGFUSE_SECRET_KEY", s.langfuse_secret_key)
        try:
            from langfuse import Langfuse

            self._client = Langfuse(
                host=s.langfuse_host, public_key=s.langfuse_public_key, secret_key=s.langfuse_secret_key
            )
        except Exception:  # telemetry không bao giờ được làm hỏng nghiệp vụ
            logger.exception("langfuse_init_failed")
            self.enabled = False

    def trace(self, name: str, *, id: str | None = None, **kwargs: Any) -> Any:
        if id is not None:
            kwargs["id"] = id
        if not self.enabled:
            return _Noop(id=id)
        try:
            return self._client.trace(name=name, **kwargs)
        except Exception:  # pragma: no cover
            logger.exception("langfuse_trace_failed")
            return _Noop(id=id)

    def score(self, trace_id: str, name: str, value: float, comment: str | None = None) -> None:
        """Ghi điểm (vd. feedback GOOD/BAD) lên trace."""
        if not self.enabled:
            return
        try:
            self._client.score(trace_id=trace_id, name=name, value=value, comment=comment)
        except Exception:  # pragma: no cover
            logger.exception("langfuse_score_failed")

    def flush(self) -> None:
        if self.enabled:
            self._client.flush()

    def shutdown(self) -> None:
        if self.enabled:
            self._client.shutdown()


@lru_cache
def get_telemetry() -> Telemetry:
    return Telemetry()
