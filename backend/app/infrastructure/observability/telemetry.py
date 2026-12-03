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
from app.core.pii_redactor import is_redaction_enabled, redact_text, redact_value

logger = logging.getLogger(__name__)

_SANITIZED_KWARGS: frozenset[str] = frozenset(
    {"input", "output", "metadata", "status_message", "comment"}
)
_CHILD_METHODS: frozenset[str] = frozenset({"span", "generation", "event"})
_UPDATE_METHODS: frozenset[str] = frozenset({"update", "end"})


def _sanitize_kwargs(kwargs: dict[str, Any]) -> dict[str, Any]:
    """Che giấu PII/secrets trong các trường payload trước khi gửi lên Langfuse."""
    if not kwargs or not is_redaction_enabled():
        return kwargs
    sanitized = dict(kwargs)
    for key in _SANITIZED_KWARGS:
        if key in sanitized and sanitized[key] is not None:
            sanitized[key] = redact_value(sanitized[key])
    return sanitized


class _SanitizedHandle:
    """Wrapper bọc trace/span/generation của Langfuse để tự động redact mọi payload con."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    @property
    def id(self) -> Any:
        return getattr(self._inner, "id", None)

    def __getattr__(self, name: str) -> Any:
        target = getattr(self._inner, name)
        if not callable(target):
            return target
        if name in _CHILD_METHODS:

            def _wrapped_child(*args: Any, **kwargs: Any) -> Any:
                result = target(*args, **_sanitize_kwargs(kwargs))
                return _SanitizedHandle(result) if result is not None else result

            return _wrapped_child
        if name in _UPDATE_METHODS:

            def _wrapped_update(*args: Any, **kwargs: Any) -> Any:
                return target(*args, **_sanitize_kwargs(kwargs))

            return _wrapped_update
        return target

    def __enter__(self) -> _SanitizedHandle:
        if hasattr(self._inner, "__enter__"):
            self._inner.__enter__()
        return self

    def __exit__(self, *exc: Any) -> bool:
        if hasattr(self._inner, "__exit__"):
            return bool(self._inner.__exit__(*exc))
        return False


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
            raw_trace = self._client.trace(name=name, **_sanitize_kwargs(kwargs))
            return _SanitizedHandle(raw_trace)
        except Exception:  # pragma: no cover
            logger.exception("langfuse_trace_failed")
            return _Noop(id=id)

    def score(self, trace_id: str, name: str, value: float, comment: str | None = None) -> None:
        """Ghi điểm (vd. feedback GOOD/BAD) lên trace."""
        if not self.enabled:
            return
        try:
            safe_comment = (
                redact_text(comment) if (comment is not None and is_redaction_enabled()) else comment
            )
            self._client.score(trace_id=trace_id, name=name, value=value, comment=safe_comment)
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
