"""Base HTTP client cho External Gateway: timeout, retry, circuit breaker, CHỈ ĐỌC (GET/HEAD)."""
import logging
import time
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.core.exceptions import ExternalSourceError

logger = logging.getLogger(__name__)

_READ_ONLY_METHODS = {"GET", "HEAD"}


class CircuitBreaker:
    def __init__(self, failure_threshold: int, recovery_seconds: int):
        self.failure_threshold = failure_threshold
        self.recovery_seconds = recovery_seconds
        self._failures = 0
        self._opened_at: float | None = None

    @property
    def is_open(self) -> bool:
        if self._opened_at is None:
            return False
        if time.monotonic() - self._opened_at >= self.recovery_seconds:
            return False  # half-open: cho phép thử lại
        return True

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self.failure_threshold:
            self._opened_at = time.monotonic()


class BaseExternalClient:
    system_code: str = "UNKNOWN"

    def __init__(self, base_url: str, api_key: str = ""):
        self._http = httpx.AsyncClient(
            base_url=base_url,
            timeout=settings.external_timeout_seconds,
            headers={"Authorization": f"Bearer {api_key}"} if api_key else {},
        )
        self._breaker = CircuitBreaker(
            settings.external_cb_failure_threshold, settings.external_cb_recovery_seconds
        )

    async def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        if method.upper() not in _READ_ONLY_METHODS:
            raise ExternalSourceError(f"{self.system_code}: chỉ cho phép thao tác đọc (read-only)")
        if self._breaker.is_open:
            raise ExternalSourceError(f"{self.system_code}: circuit breaker đang mở")

        @retry(
            reraise=True,
            stop=stop_after_attempt(settings.external_max_retries + 1),
            wait=wait_exponential(multiplier=0.5, max=5),
            retry=retry_if_exception_type((httpx.TransportError, httpx.TimeoutException)),
        )
        async def _do() -> httpx.Response:
            resp = await self._http.request(method, url, **kwargs)
            resp.raise_for_status()
            return resp

        try:
            resp = await _do()
        except (httpx.HTTPError, httpx.TimeoutException) as exc:
            self._breaker.record_failure()
            logger.warning("External %s failed: %s", self.system_code, exc)
            raise ExternalSourceError(f"{self.system_code}: {exc}") from exc
        self._breaker.record_success()
        return resp

    async def _get_json(self, url: str, **kwargs: Any) -> Any:
        return (await self._request("GET", url, **kwargs)).json()

    async def aclose(self) -> None:
        await self._http.aclose()
