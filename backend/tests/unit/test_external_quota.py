"""AI-04: hạn mức gọi nguồn ngoài, giới hạn đồng thời, circuit breaker."""

from __future__ import annotations

import asyncio
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app.core.exceptions import CircuitOpenError, ExternalQuotaExceededError
from app.infrastructure.external.base_client import BaseExternalClient, CircuitBreaker
from app.modules.external_query.services import external_query_service as svc_module
from app.modules.external_query.services.external_query_service import (
    ExternalQueryService,
    _not_sent,
)


def _service(monkeypatch, *, used: int, quota_cic: int = 5, quota_t24: int = 20):
    monkeypatch.setattr(
        svc_module,
        "get_settings",
        lambda: SimpleNamespace(external_daily_quota_cic=quota_cic, external_daily_quota_t24=quota_t24),
    )
    gateway = AsyncMock()
    svc = ExternalQueryService(AsyncMock(), gateway=gateway)
    svc.records.lock_and_count_calls_since = AsyncMock(return_value=used)
    return svc, gateway


@pytest.mark.parametrize("system", ["CIC", "T24"])
async def test_quota_blocks_before_calling_gateway(monkeypatch, system):
    svc, gateway = _service(monkeypatch, used=20)
    kwargs = {"workspace_id": uuid.uuid4(), "ctx": None, "user_id": uuid.uuid4(), "run_id": None}
    with pytest.raises(ExternalQuotaExceededError):
        if system == "CIC":
            await svc._fetch_cic_live(lookup_tax="0101", **kwargs)
        else:
            await svc._fetch_t24_live(lookup_cif="C1", start_date=None, end_date=None, **kwargs)
    gateway.cic.get_credit_report.assert_not_called()
    gateway.t24.get_accounts.assert_not_called()


async def test_quota_allows_below_limit_and_zero_means_unlimited(monkeypatch):
    svc, _ = _service(monkeypatch, used=4)
    await svc._check_daily_quota(uuid.uuid4(), "CIC")

    svc, _ = _service(monkeypatch, used=999, quota_cic=0)
    await svc._check_daily_quota(uuid.uuid4(), "CIC")
    svc.records.lock_and_count_calls_since.assert_not_called()


def test_circuit_open_is_marked_not_sent():
    assert _not_sent(CircuitOpenError("CIC")) == {"not_sent": True}
    assert _not_sent(RuntimeError("boom")) == {}


async def test_client_limits_concurrency():
    active = peak = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        return httpx.Response(200, json={})

    client = BaseExternalClient("http://x", transport=httpx.MockTransport(handler), max_retries=0)
    client._slots = asyncio.Semaphore(2)
    await asyncio.gather(*(client.get_json("/a") for _ in range(6)))
    await client.aclose()
    assert peak == 2


def test_breaker_reports_state_changes():
    breaker = CircuitBreaker(failure_threshold=2, reset_seconds=60)
    assert breaker.record_failure() is False
    assert breaker.record_failure() is True  # vừa mở
    assert breaker.record_failure() is False  # đang mở sẵn
    assert breaker.record_success() is True  # vừa đóng
    assert breaker.record_success() is False
