"""SEC-02: giới hạn đăng nhập sai & khoá tạm."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest

from app.core import enums
from app.core.exceptions import TooManyRequestsError, UnauthorizedError
from app.core.security import hash_password
from app.modules.identity.models import User
from app.modules.identity.services import login_throttle
from app.modules.identity.services.auth_service import AuthService


class _FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, int] = {}
        self.expiry: dict[str, int] = {}

    async def incr(self, key: str) -> int:
        self.data[key] = self.data.get(key, 0) + 1
        return self.data[key]

    async def expire(self, key: str, seconds: int) -> None:
        self.expiry[key] = seconds

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.data[key] = 1
        self.expiry[key] = ex or -1

    async def ttl(self, key: str) -> int:
        return self.expiry.get(key, -2) if key in self.data else -2

    async def delete(self, key: str) -> None:
        self.data.pop(key, None)
        self.expiry.pop(key, None)


def _settings(**over):
    base = {
        "login_throttle_enabled": True,
        "login_max_failures": 5,
        "login_ip_max_failures": 20,
        "login_window_seconds": 900,
        "login_lockout_seconds": 900,
    }
    return SimpleNamespace(**(base | over))


@pytest.fixture
def redis(monkeypatch):
    fake = _FakeRedis()
    monkeypatch.setattr(login_throttle, "get_redis", lambda: fake)
    monkeypatch.setattr(login_throttle, "get_settings", lambda: _settings())
    return fake


def _service() -> AuthService:
    user = User(
        user_id=uuid.uuid4(),
        username="analyst",
        email="a@example.com",
        password_hash=hash_password("analyst123"),
        role=enums.UserRole.ANALYST,
        is_active=True,
    )

    class _Repo:
        async def get_by_username(self, username: str) -> User | None:
            return user if username == user.username else None

    svc = AuthService(session=None)  # type: ignore[arg-type]
    svc.users = _Repo()  # type: ignore[assignment]
    return svc


async def _fail(svc: AuthService, times: int, username: str = "analyst", ip: str = "1.1.1.1") -> None:
    for _ in range(times):
        with pytest.raises(UnauthorizedError):
            await svc.login(username, "wrong", ip)


async def test_locks_after_max_failures_even_with_right_password(redis):
    svc = _service()
    await _fail(svc, 5)
    with pytest.raises(TooManyRequestsError) as exc:
        await svc.login("analyst", "analyst123", "1.1.1.1")
    assert exc.value.headers["Retry-After"] == "900"
    # IP khác không bị ảnh hưởng: kẻ tấn công không khoá được chủ tài khoản
    await svc.login("analyst", "analyst123", "2.2.2.2")


async def test_success_resets_counter(redis):
    svc = _service()
    await _fail(svc, 4)
    await svc.login("analyst", "analyst123", "1.1.1.1")
    await _fail(svc, 4)
    await svc.login("analyst", "analyst123", "1.1.1.1")


async def test_username_case_and_unknown_user_are_counted(redis):
    svc = _service()
    await _fail(svc, 3, username="ghost")
    await _fail(svc, 2, username="GHOST")
    with pytest.raises(TooManyRequestsError):
        await svc.login("Ghost", "wrong", "1.1.1.1")


async def test_ip_limit_across_usernames(redis):
    svc = _service()
    for i in range(20):
        await _fail(svc, 1, username=f"user{i}")
    with pytest.raises(TooManyRequestsError):
        await svc.login("analyst", "analyst123", "1.1.1.1")


async def test_fail_open_when_redis_down(monkeypatch):
    def _broken():
        raise ConnectionError("redis down")

    monkeypatch.setattr(login_throttle, "get_redis", _broken)
    monkeypatch.setattr(login_throttle, "get_settings", lambda: _settings())
    svc = _service()
    await _fail(svc, 10)
    await svc.login("analyst", "analyst123", "1.1.1.1")


async def test_http_429_response_has_retry_after():
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient

    from app.core.exceptions import install_exception_handlers

    app = FastAPI()
    install_exception_handlers(app)

    @app.get("/x")
    async def _x():
        raise TooManyRequestsError("chậm lại", retry_after=60)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as client:
        res = await client.get("/x")
    assert res.status_code == 429
    assert res.headers["Retry-After"] == "60"
    assert res.json()["error"]["code"] == "TOO_MANY_REQUESTS"
