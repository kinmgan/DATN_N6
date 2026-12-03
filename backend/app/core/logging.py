"""Logging có correlation / request id (contextvar) + middleware ASGI thuần.

Middleware ASGI thuần (không dùng BaseHTTPMiddleware) để không làm hỏng SSE.
"""

from __future__ import annotations

import json
import logging
import sys
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime

from app.core.pii_redactor import is_redaction_enabled, redact_text, redact_value

_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)

REQUEST_ID_HEADER = "x-request-id"
_STANDARD_LOG_ATTRS = frozenset(logging.makeLogRecord({}).__dict__) | {"message", "asctime", "request_id"}


def get_request_id() -> str | None:
    return _request_id.get()


def set_request_id(value: str | None) -> None:
    _request_id.set(value)


class _RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id() or "-"
        return True


class _PiiRedactionFilter(logging.Filter):
    """Che giấu PII & secrets trong log message và các trường extra trước khi xuất log."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not is_redaction_enabled():
            return True
        try:
            formatted = record.getMessage()
            record.msg = redact_text(formatted)
            record.args = ()
            for key in list(record.__dict__.keys()):
                if key not in _STANDARD_LOG_ATTRS:
                    record.__dict__[key] = redact_value(record.__dict__[key], key=key)
        except Exception:  # pragma: no cover - redaction không bao giờ được làm hỏng logging
            pass
        return True


class _SafeTextFormatter(logging.Formatter):
    def formatException(self, ei) -> str:
        text = super().formatException(ei)
        return redact_text(text) if is_redaction_enabled() else text


class JsonFormatter(logging.Formatter):
    _skip = _STANDARD_LOG_ATTRS

    def format(self, record: logging.LogRecord) -> str:
        data = {
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }
        data.update({k: v for k, v in record.__dict__.items() if k not in self._skip})
        if record.exc_info:
            exc_text = self.formatException(record.exc_info)
            data["exc"] = redact_text(exc_text) if is_redaction_enabled() else exc_text
        return json.dumps(data, ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO", json_logs: bool = False) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(_RequestIdFilter())
    handler.addFilter(_PiiRedactionFilter())
    handler.setFormatter(
        JsonFormatter()
        if json_logs
        else _SafeTextFormatter("%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s")
    )
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
    for noisy in ("uvicorn.access", "botocore", "aiobotocore", "httpx"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


class RequestIdMiddleware:
    """Gắn X-Request-ID cho mỗi request (lấy từ header nếu có, không thì sinh mới)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers") or [])
        rid = headers.get(REQUEST_ID_HEADER.encode(), b"").decode() or uuid.uuid4().hex
        token = _request_id.set(rid)

        async def send_with_id(message):
            if message["type"] == "http.response.start":
                message.setdefault("headers", []).append((REQUEST_ID_HEADER.encode(), rid.encode()))
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            _request_id.reset(token)
