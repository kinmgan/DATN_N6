"""Client HTTP nền cho nguồn ngoài: timeout, retry, circuit breaker, CHỈ ĐỌC (NFR-002/003)."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.exceptions import CircuitOpenError, ExternalSourceError, ReadOnlyViolationError

logger = logging.getLogger(__name__)

_READ_METHODS = {"GET", "HEAD", "OPTIONS"}


class CircuitBreaker:
    """closed -> open (sau N lỗi liên tiếp) -> half-open (sau reset_seconds) -> closed."""

    def __init__(self, failure_threshold: int, reset_seconds: float):
        self.failure_threshold = failure_threshold
        self.reset_seconds = reset_seconds
        self._failures = 0
        self._opened_at: float | None = None

    @property
    def is_open(self) -> bool:
        if self._opened_at is None:
            return False
        if time.monotonic() - self._opened_at >= self.reset_seconds:
            return False  # half-open: cho phép thử 1 lần
        return True

    def record_success(self) -> bool:
        """Trả True nếu lần thành công này đóng lại mạch đang mở."""
        was_open = self._opened_at is not None
        self._failures, self._opened_at = 0, None
        return was_open

    def record_failure(self) -> bool:
        """Trả True nếu lần lỗi này mở (hoặc mở lại sau half-open) mạch."""
        self._failures += 1
        if self._failures >= self.failure_threshold:
            newly = not self.is_open
            self._opened_at = time.monotonic()
            return newly
        return False


class BaseExternalClient:
    system_code: str = "UNKNOWN"
    health_path: str = "/health"

    def __init__(
        self,
        base_url: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
        breaker: CircuitBreaker | None = None,
    ):
        s = get_settings()
        headers = {"Authorization": f"Bearer {s.external_api_key}"} if s.external_api_key else {}
        self._http = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout or s.external_timeout_seconds,
            headers=headers,
            transport=transport,
        )
        self._retries = s.external_max_retries if max_retries is None else max_retries
        self._backoff = s.external_retry_backoff_seconds
        self._breaker = breaker or CircuitBreaker(s.breaker_failure_threshold, s.breaker_reset_seconds)
        self._slots = asyncio.Semaphore(max(1, s.external_max_concurrency))

    async def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        if method.upper() not in _READ_METHODS:
            raise ReadOnlyViolationError(f"{self.system_code}: method {method} bị cấm (chỉ đọc)")
        return await self._send(method, path, **kwargs)

    async def _read_only_post(self, path: str, json: Any) -> httpx.Response:
        """POST dùng cho API tra cứu (body chứa tiêu chí tìm kiếm). Chỉ dùng cho endpoint KHÔNG ghi dữ liệu."""
        return await self._send("POST", path, json=json)

    async def _send(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        if self._breaker.is_open:
            raise CircuitOpenError(self.system_code, f"{self.system_code}: circuit breaker đang mở")
        last: Exception | None = None
        for attempt in range(self._retries + 1):
            try:
                async with self._slots:  # không giữ chỗ trong lúc backoff
                    resp = await self._http.request(method, path, **kwargs)
                if resp.status_code >= 500:
                    raise httpx.HTTPStatusError("server error", request=resp.request, response=resp)
                if self._breaker.record_success():
                    logger.info("circuit_closed", extra={"system": self.system_code})
                return resp
            except (httpx.TransportError, httpx.HTTPStatusError) as e:
                last = e
                if self._breaker.record_failure():
                    logger.warning("circuit_opened", extra={"system": self.system_code})
                logger.warning("external_call_failed", extra={"system": self.system_code, "attempt": attempt})
                if attempt < self._retries:
                    await asyncio.sleep(self._backoff * (2**attempt))
        raise ExternalSourceError(self.system_code, details=str(last)) from last

    async def get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        resp = await self._request("GET", path, params=params)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()

    async def ping(self) -> bool:
        resp = await self._request("GET", self.health_path)
        return resp.status_code < 400

    async def aclose(self) -> None:
        await self._http.aclose()
