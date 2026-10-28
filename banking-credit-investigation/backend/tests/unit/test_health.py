"""Smoke test: app khởi tạo được và /health trả 200 (không cần DB/Redis)."""
from httpx import ASGITransport, AsyncClient

from app.run_api import app


async def test_health():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
