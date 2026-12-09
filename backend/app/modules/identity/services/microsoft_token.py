"""Kiểm tra `id_token` do Microsoft Entra ID cấp (SSO).

Backend tự xác minh, KHÔNG tin dữ liệu frontend gửi lên: chữ ký (JWKS của Microsoft), `aud` = client ID
của app, `exp`/`nbf`/`iat`, `tid` thuộc danh sách được phép và `iss` khớp đúng tenant đó.
`nonce` do MSAL.js kiểm ở trình duyệt (backend không phát nonce nên không đối chiếu được).
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import httpx
import jwt
from jwt.algorithms import RSAAlgorithm

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError

logger = logging.getLogger(__name__)

# Tenant cố định của mọi tài khoản Microsoft cá nhân (Outlook/Hotmail/Live...).
MS_PERSONAL_TENANT_ID = "9188040d-6c67-4c5b-b112-36a304b66dad"

_INVALID = "Đăng nhập Microsoft không hợp lệ, vui lòng thử lại"
_MIN_REFETCH_SECONDS = 60  # chống bị ép tải lại JWKS liên tục bằng token có kid lạ

JwksFetcher = Callable[[], Awaitable[dict[str, Any]]]


@dataclass(frozen=True)
class MicrosoftIdentity:
    tenant_id: str
    object_id: str
    email: str | None


async def _fetch_jwks_from_microsoft() -> dict[str, Any]:
    url = f"{get_settings().ms_authority_host}/common/discovery/v2.0/keys"
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return resp.json()


class MicrosoftTokenVerifier:
    def __init__(self, fetch_jwks: JwksFetcher | None = None) -> None:
        self._fetch = fetch_jwks or _fetch_jwks_from_microsoft
        self._keys: dict[str, Any] = {}
        self._fetched_at: float = float("-inf")
        self._lock = asyncio.Lock()

    async def _signing_key(self, kid: str) -> Any:
        ttl = get_settings().ms_jwks_cache_seconds
        async with self._lock:
            now = time.monotonic()
            expired = now - self._fetched_at > ttl
            unknown = kid not in self._keys and now - self._fetched_at > _MIN_REFETCH_SECONDS
            if expired or unknown:
                try:
                    jwks = await self._fetch()
                except Exception:  # mạng/Microsoft lỗi: không có khoá cũ để dùng thì từ chối
                    logger.warning("Không tải được JWKS của Microsoft", exc_info=True)
                    if kid not in self._keys:
                        raise UnauthorizedError("Không kết nối được tới Microsoft, vui lòng thử lại sau") from None
                else:
                    self._keys = {
                        k["kid"]: RSAAlgorithm.from_jwk(k)
                        for k in jwks.get("keys", [])
                        if k.get("kty") == "RSA" and k.get("kid")
                    }
                    self._fetched_at = now
            key = self._keys.get(kid)
        if key is None:
            raise UnauthorizedError(_INVALID)
        return key

    async def verify(self, id_token: str) -> MicrosoftIdentity:
        s = get_settings()
        try:
            header = jwt.get_unverified_header(id_token)
        except jwt.PyJWTError:
            raise UnauthorizedError(_INVALID) from None
        kid = header.get("kid")
        if header.get("alg") != "RS256" or not kid:
            raise UnauthorizedError(_INVALID)

        key = await self._signing_key(kid)
        try:
            claims = jwt.decode(
                id_token,
                key,
                algorithms=["RS256"],
                audience=s.ms_client_id,
                options={"require": ["exp", "iat", "aud", "iss"]},
                leeway=30,
            )
        except jwt.PyJWTError:
            raise UnauthorizedError(_INVALID) from None

        tenant_id, object_id = claims.get("tid"), claims.get("oid")
        if not isinstance(tenant_id, str) or not isinstance(object_id, str) or not tenant_id or not object_id:
            raise UnauthorizedError(_INVALID)
        if tenant_id not in s.ms_allowed_tenant_ids:
            raise UnauthorizedError("Tài khoản Microsoft thuộc tổ chức không được phép đăng nhập")
        if claims.get("iss") != f"{s.ms_authority_host}/{tenant_id}/v2.0":
            raise UnauthorizedError(_INVALID)

        email = claims.get("email") or claims.get("preferred_username")
        email = email.strip().lower() if isinstance(email, str) and "@" in email else None
        return MicrosoftIdentity(tenant_id=tenant_id, object_id=object_id, email=email)


_default_verifier = MicrosoftTokenVerifier()


def get_default_verifier() -> MicrosoftTokenVerifier:
    return _default_verifier
