"""SSO Microsoft qua API thật + Postgres: liên kết lần đầu, đăng nhập lại theo oid, ràng buộc DB."""

from __future__ import annotations

import time
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.enums import UserRole
from app.core.security import hash_password
from app.modules.identity.models import User
from app.modules.identity.services import microsoft_token
from app.modules.identity.services.microsoft_token import MS_PERSONAL_TENANT_ID

pytestmark = pytest.mark.integration

CLIENT_ID = "11111111-2222-3333-4444-555555555555"
HOST = "https://login.microsoftonline.com"
_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _token(oid: str = "oid-1", email: str = "sso.analyst@example.com") -> str:
    now = int(time.time())
    claims: dict[str, Any] = {
        "iss": f"{HOST}/{MS_PERSONAL_TENANT_ID}/v2.0",
        "aud": CLIENT_ID,
        "tid": MS_PERSONAL_TENANT_ID,
        "oid": oid,
        "email": email,
        "iat": now,
        "nbf": now,
        "exp": now + 3600,
    }
    return jwt.encode(claims, _KEY, algorithm="RS256", headers={"kid": "k1"})


@pytest.fixture(autouse=True)
def _sso(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "sso_microsoft_enabled", True)
    monkeypatch.setattr(s, "ms_client_id", CLIENT_ID)
    monkeypatch.setattr(s, "ms_allowed_tenant_ids", [MS_PERSONAL_TENANT_ID])
    jwk = RSAAlgorithm.to_jwk(_KEY.public_key(), as_dict=True)

    async def fetch() -> dict[str, Any]:
        return {"keys": [{**jwk, "kid": "k1"}]}

    verifier = microsoft_token.MicrosoftTokenVerifier(fetch)
    monkeypatch.setattr(microsoft_token, "_default_verifier", verifier)


@pytest.fixture
async def client(session):
    from app.run_api import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        yield c


async def _make_user(session, email="sso.analyst@example.com", username="sso1") -> User:
    user = User(username=username, email=email, password_hash=hash_password("pw"), role=UserRole.ANALYST)
    session.add(user)
    await session.commit()
    return user


async def test_sso_links_then_logs_in_by_oid(client, session):
    user = await _make_user(session)

    r = await client.post("/api/v1/auth/sso/microsoft", json={"id_token": _token()})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["user"]["username"] == "sso1" and body["user"]["role"] == "ANALYST"

    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200 and me.json()["user_id"] == str(user.user_id)

    await session.refresh(user)
    assert (user.auth_provider, user.external_tenant_id, user.external_object_id) == (
        "MICROSOFT",
        MS_PERSONAL_TENANT_ID,
        "oid-1",
    )

    # Đổi email bên Microsoft: vẫn vào được vì khớp theo oid.
    again = await client.post("/api/v1/auth/sso/microsoft", json={"id_token": _token(email="renamed@example.com")})
    assert again.status_code == 200


async def test_sso_rejects_unprovisioned_and_bad_token(client, session):
    await _make_user(session, email="other@example.com")

    r = await client.post("/api/v1/auth/sso/microsoft", json={"id_token": _token()})
    assert r.status_code == 403

    r = await client.post("/api/v1/auth/sso/microsoft", json={"id_token": "x" * 40})
    assert r.status_code == 401

    assert (await session.scalars(select(User))).all().__len__() == 1  # không tự tạo tài khoản


async def test_sso_disabled_returns_404(client, session, monkeypatch):
    monkeypatch.setattr(get_settings(), "sso_microsoft_enabled", False)
    r = await client.post("/api/v1/auth/sso/microsoft", json={"id_token": _token()})
    assert r.status_code == 404


async def test_password_login_still_works_for_linked_user(client, session):
    await _make_user(session)
    await client.post("/api/v1/auth/sso/microsoft", json={"id_token": _token()})
    r = await client.post("/api/v1/auth/login", json={"username": "sso1", "password": "pw"})
    assert r.status_code == 200


async def test_db_rejects_duplicate_identity_and_half_identity(session):
    a = await _make_user(session, "a@example.com", "ua")
    b = await _make_user(session, "b@example.com", "ub")
    b_id = b.user_id
    a.external_tenant_id, a.external_object_id = "t", "o"
    await session.commit()

    b.external_tenant_id, b.external_object_id = "t", "o"  # trùng cặp
    with pytest.raises(IntegrityError):
        await session.commit()
    await session.rollback()

    b = await session.get(User, b_id)
    b.external_tenant_id = "t"  # chỉ có tid, thiếu oid
    with pytest.raises(IntegrityError):
        await session.commit()
