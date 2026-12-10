"""SSO Microsoft: kiểm id_token (khoá/JWKS giả, không gọi Microsoft thật) và quy tắc liên kết tài khoản."""

from __future__ import annotations

import time
import uuid
from types import SimpleNamespace
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

from app.core.config import get_settings
from app.core.enums import UserRole
from app.core.exceptions import ForbiddenError, NotFoundError, UnauthorizedError
from app.core.security import decode_access_token
from app.modules.identity.services.microsoft_token import MS_PERSONAL_TENANT_ID, MicrosoftTokenVerifier
from app.modules.identity.services.sso_service import SsoService

CLIENT_ID = "11111111-2222-3333-4444-555555555555"
TENANT = MS_PERSONAL_TENANT_ID
OTHER_TENANT = "99999999-8888-7777-6666-555555555555"
HOST = "https://login.microsoftonline.com"

_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _jwks(key=_KEY, kid="k1") -> dict[str, Any]:
    jwk = RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
    return {"keys": [{**jwk, "kid": kid, "use": "sig", "alg": "RS256"}]}


def _token(key=_KEY, kid="k1", **overrides: Any) -> str:
    now = int(time.time())
    claims: dict[str, Any] = {
        "iss": f"{HOST}/{TENANT}/v2.0",
        "aud": CLIENT_ID,
        "tid": TENANT,
        "oid": "oid-1",
        "sub": "sub-1",
        "email": "Analyst@Example.com",
        "iat": now,
        "nbf": now,
        "exp": now + 3600,
    }
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": kid})


@pytest.fixture(autouse=True)
def _sso_settings(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "sso_microsoft_enabled", True)
    monkeypatch.setattr(s, "ms_client_id", CLIENT_ID)
    monkeypatch.setattr(s, "ms_allowed_tenant_ids", [TENANT])
    monkeypatch.setattr(s, "ms_authority_host", HOST)


def _verifier(jwks: dict[str, Any] | None = None) -> tuple[MicrosoftTokenVerifier, list[int]]:
    calls: list[int] = []

    async def fetch() -> dict[str, Any]:
        calls.append(1)
        return jwks if jwks is not None else _jwks()

    return MicrosoftTokenVerifier(fetch), calls


# ---------------------------------------------------------------- id_token


async def test_valid_token_returns_identity_with_normalized_email():
    v, _ = _verifier()
    ident = await v.verify(_token())
    assert (ident.tenant_id, ident.object_id, ident.email) == (TENANT, "oid-1", "analyst@example.com")


async def test_email_falls_back_to_preferred_username():
    v, _ = _verifier()
    ident = await v.verify(_token(email=None, preferred_username="a@b.com"))
    assert ident.email == "a@b.com"


@pytest.mark.parametrize(
    "overrides",
    [
        {"aud": "another-app"},  # token cấp cho app khác
        {"exp": int(time.time()) - 3600},  # hết hạn
        {"nbf": int(time.time()) + 3600},  # chưa có hiệu lực
        {"oid": None},  # thiếu oid
        {"tid": None},  # thiếu tid
        {"iss": f"{HOST}/{OTHER_TENANT}/v2.0"},  # iss không khớp tid
    ],
)
async def test_invalid_claims_rejected(overrides):
    v, _ = _verifier()
    with pytest.raises(UnauthorizedError):
        await v.verify(_token(**overrides))


async def test_tenant_not_allowed_rejected():
    v, _ = _verifier()
    token = _token(tid=OTHER_TENANT, iss=f"{HOST}/{OTHER_TENANT}/v2.0")
    with pytest.raises(UnauthorizedError, match="không được phép"):
        await v.verify(token)


async def test_wrong_signature_rejected():
    v, _ = _verifier()
    with pytest.raises(UnauthorizedError):
        await v.verify(_token(key=_OTHER_KEY))  # cùng kid nhưng ký bằng khoá khác


async def test_non_rs256_algorithm_rejected():
    v, _ = _verifier()
    forged = jwt.encode(
        {"aud": CLIENT_ID, "tid": TENANT, "oid": "x", "iss": f"{HOST}/{TENANT}/v2.0"},
        "x" * 40,
        algorithm="HS256",
        headers={"kid": "k1"},
    )
    with pytest.raises(UnauthorizedError):
        await v.verify(forged)


async def test_garbage_token_rejected():
    v, _ = _verifier()
    with pytest.raises(UnauthorizedError):
        await v.verify("not-a-jwt-at-all")


async def test_jwks_cached_and_refetched_only_for_unknown_kid():
    v, calls = _verifier()
    await v.verify(_token())
    await v.verify(_token())
    assert len(calls) == 1  # lần 2 dùng cache
    with pytest.raises(UnauthorizedError):
        await v.verify(_token(kid="unknown"))  # kid lạ: chưa quá 60 giây nên không tải lại
    assert len(calls) == 1


async def test_jwks_fetch_failure_rejected():
    async def boom() -> dict[str, Any]:
        raise RuntimeError("network down")

    with pytest.raises(UnauthorizedError, match="kết nối"):
        await MicrosoftTokenVerifier(boom).verify(_token())


# ---------------------------------------------------------------- liên kết tài khoản


class _FakeUsers:
    def __init__(self, *users: SimpleNamespace) -> None:
        self.users = list(users)

    async def get_by_external_identity(self, tid: str, oid: str):
        return next((u for u in self.users if (u.external_tenant_id, u.external_object_id) == (tid, oid)), None)

    async def get_by_email_ci(self, email: str):
        return next((u for u in self.users if u.email.lower() == email.lower()), None)

    async def update(self, user: SimpleNamespace, **values: Any):
        for k, val in values.items():
            setattr(user, k, val)
        return user


def _user(email="analyst@example.com", role=UserRole.ANALYST, active=True, tid=None, oid=None):
    return SimpleNamespace(
        user_id=uuid.uuid4(),
        email=email,
        role=role,
        is_active=active,
        auth_provider="LOCAL" if oid is None else "MICROSOFT",
        external_tenant_id=tid,
        external_object_id=oid,
    )


def _service(*users: SimpleNamespace) -> SsoService:
    v, _ = _verifier()
    svc = SsoService(None, verifier=v)  # type: ignore[arg-type]
    svc.users = _FakeUsers(*users)  # type: ignore[assignment]
    return svc


async def test_first_login_links_by_email_case_insensitive_and_issues_internal_jwt():
    user = _user(email="ANALYST@example.com")
    token, got = await _service(user).login_microsoft(_token())
    assert got is user
    assert (user.auth_provider, user.external_tenant_id, user.external_object_id) == ("MICROSOFT", TENANT, "oid-1")
    payload = decode_access_token(token)
    assert payload["sub"] == str(user.user_id) and payload["role"] == "ANALYST"


async def test_later_login_matches_by_oid_even_if_email_changed():
    user = _user(email="old@example.com", tid=TENANT, oid="oid-1")
    _, got = await _service(user).login_microsoft(_token(email="brand-new@example.com"))
    assert got is user


async def test_admin_role_comes_from_internal_db():
    user = _user(role=UserRole.ADMIN)
    token, _ = await _service(user).login_microsoft(_token())
    assert decode_access_token(token)["role"] == "ADMIN"


async def test_unprovisioned_account_rejected_and_not_created():
    svc = _service(_user(email="someone-else@example.com"))
    with pytest.raises(ForbiddenError):
        await svc.login_microsoft(_token())
    assert len(svc.users.users) == 1  # type: ignore[attr-defined]


async def test_inactive_account_rejected():
    with pytest.raises(ForbiddenError):
        await _service(_user(active=False)).login_microsoft(_token())


async def test_email_match_cannot_hijack_account_linked_to_another_identity():
    victim = _user(tid=TENANT, oid="someone-elses-oid")
    with pytest.raises(ForbiddenError):
        await _service(victim).login_microsoft(_token(oid="attacker-oid"))
    assert victim.external_object_id == "someone-elses-oid"


async def test_disabled_flag_hides_endpoint(monkeypatch):
    monkeypatch.setattr(get_settings(), "sso_microsoft_enabled", False)
    with pytest.raises(NotFoundError):
        await _service(_user()).login_microsoft(_token())


def test_prod_guard_requires_sso_settings(monkeypatch):
    from app.core.config import Settings

    base = {
        "env": "prod",
        "jwt_secret": "x" * 40,
        "minio_access_key": "k",
        "minio_secret_key": "s",
        "database_url": "postgresql+asyncpg://u:p@db/x",
        "cors_origins": ["https://app.example.com"],
        "sso_microsoft_enabled": True,
    }
    with pytest.raises(ValueError, match="MS_CLIENT_ID"):
        Settings(**base)
    Settings(**base, ms_client_id=CLIENT_ID, ms_allowed_tenant_ids=[TENANT])
