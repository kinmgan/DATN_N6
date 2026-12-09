"""Thu hồi phiên (SEC-03): denylist `jti` khi logout + mốc `valid_after` khi đổi mật khẩu.

Lưu trên Redis, TTL tự xoá khi token hết hạn nên không phình. Không cần migration.
Khi Redis lỗi: FAIL-OPEN (log cảnh báo, vẫn cho qua) — đánh đổi giữa sẵn sàng và bảo mật; kiểm tra
`is_active` / role trong DB ở `AuthService.authenticate_token` vẫn hoạt động độc lập với Redis.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from app.core.config import get_settings
from app.infrastructure.redis import get_redis

logger = logging.getLogger(__name__)

_REVOKED_PREFIX = "auth:revoked:"
_VALID_AFTER_PREFIX = "auth:valid_after:"


def _revoked_key(jti: str) -> str:
    return f"{_REVOKED_PREFIX}{jti}"


def _valid_after_key(user_id: uuid.UUID | str) -> str:
    return f"{_VALID_AFTER_PREFIX}{user_id}"


async def revoke_token(payload: dict[str, Any]) -> None:
    """Đưa `jti` của token vào denylist tới hết hạn của chính token."""
    jti = payload.get("jti")
    if not jti:
        return  # token cũ trước khi có jti: không thu hồi được từng token, tự hết hạn
    ttl = max(1, int(payload.get("exp", 0) - time.time()))
    try:
        await get_redis().set(_revoked_key(str(jti)), "1", ex=ttl)
    except Exception:  # noqa: BLE001 - fail-open
        logger.warning("token_revoke_redis_error", exc_info=True)


async def invalidate_user_tokens(user_id: uuid.UUID) -> None:
    """Vô hiệu mọi token của user phát ra tại hoặc trước thời điểm này (dùng khi đổi mật khẩu)."""
    ttl = get_settings().access_token_expire_minutes * 60 + 60
    try:
        await get_redis().set(_valid_after_key(user_id), str(int(time.time())), ex=ttl)
    except Exception:  # noqa: BLE001 - fail-open
        logger.warning("token_invalidate_redis_error", exc_info=True)


async def is_token_revoked(payload: dict[str, Any]) -> bool:
    """True nếu token đã logout (jti trong denylist) hoặc phát ra trước mốc `valid_after` của user."""
    jti = payload.get("jti")
    sub = payload.get("sub")
    keys = [_valid_after_key(sub)] if sub else []
    if jti:
        keys.append(_revoked_key(str(jti)))
    if not keys:
        return False
    try:
        values = await get_redis().mget(keys)
    except Exception:  # noqa: BLE001 - fail-open
        logger.warning("token_revocation_check_redis_error", exc_info=True)
        return False

    by_key = dict(zip(keys, values, strict=True))
    if jti and by_key.get(_revoked_key(str(jti))):
        return True
    valid_after = by_key.get(_valid_after_key(sub)) if sub else None
    if valid_after is not None:
        try:
            return int(payload.get("iat", 0)) <= int(valid_after)
        except (TypeError, ValueError):
            return False
    return False
