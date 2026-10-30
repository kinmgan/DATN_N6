import httpx
import pytest

from app.core.exceptions import CircuitOpenError, ExternalSourceError, ReadOnlyViolationError
from app.infrastructure.external.base_client import BaseExternalClient, CircuitBreaker
from app.infrastructure.external.factory import build_external_gateway


class _Client(BaseExternalClient):
    system_code = "TEST"


def _client(handler, **kw):
    return _Client("http://x", transport=httpx.MockTransport(handler), max_retries=kw.pop("max_retries", 1), **kw)


async def test_get_json_and_404_is_none():
    c = _client(lambda r: httpx.Response(200, json={"ok": 1}) if r.url.path == "/a" else httpx.Response(404))
    assert await c.get_json("/a") == {"ok": 1}
    assert await c.get_json("/missing") is None


async def test_write_methods_are_forbidden():
    c = _client(lambda r: httpx.Response(200))
    for m in ("POST", "PUT", "PATCH", "DELETE"):
        with pytest.raises(ReadOnlyViolationError):
            await c._request(m, "/x")


async def test_retry_then_circuit_opens():
    calls = {"n": 0}

    def handler(_):
        calls["n"] += 1
        return httpx.Response(503)

    c = _client(handler, breaker=CircuitBreaker(failure_threshold=2, reset_seconds=60), max_retries=1)
    c._backoff = 0
    with pytest.raises(ExternalSourceError):
        await c.get_json("/x")
    assert calls["n"] == 2  # 1 lần đầu + 1 retry
    with pytest.raises(CircuitOpenError):
        await c.get_json("/x")
    assert calls["n"] == 2  # breaker mở: không gọi thêm


async def test_mock_gateway_serves_seed_data():
    gw = build_external_gateway()
    apps = await gw.los.list_applications()
    assert len(apps) == 2
    report = await gw.cic.get_credit_report(apps[0].company.tax_code)
    assert report and report.risk_group == "1"
    accounts = await gw.t24.get_accounts(apps[0].company.cif_code)
    assert accounts and accounts[0].balance > 0
    docs = await gw.dms.list_documents(apps[0].application_id)
    data, mime = await gw.dms.download(docs[0].document_id)
    assert mime == "text/plain" and data
