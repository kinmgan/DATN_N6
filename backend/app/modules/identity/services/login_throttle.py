"""Giới hạn đăng nhập sai & khoá tạm (SEC-02), đếm trên Redis.

Hai bộ đếm:
- (username, IP): chặn dò mật khẩu một tài khoản. Không khoá theo username thuần để kẻ tấn công
  không cố tình khoá được tài khoản người khác từ IP của chúng.
- IP: ngưỡng cao hơn, chặn một IP dò nhiều tài khoản.

Đếm cả username không tồn tại (không lộ tài khoản có hay không).
Khi Redis lỗi: FAIL-OPEN (log cảnh báo, vẫn cho đăng nhập), cùng chính sách với token_revocation.
"""

from __future__ import annotations

import logging

from app.core.config import get_settings
from app.infrastructure.redis import get_redis

logger = logging.getLogger(__name__)


def _scopes(username: str, ip: str) -> tuple[str, str]:
    user = username.strip().lower()[:100]
    return f"user:{user}:{ip}", f"ip:{ip}"


async def locked_seconds(username: str, ip: str) -> int:
    """Số giây còn bị khoá (0 = không khoá)."""
    if not get_settings().login_throttle_enabled:
        return 0
    try:
        redis = get_redis()
        ttls = [await redis.ttl(f"login:lock:{scope}") for scope in _scopes(username, ip)]
    except Exception:  # noqa: BLE001 - fail-open
        logger.warning("login_throttle_redis_error", exc_info=True)
        return 0
    return max(0, *ttls)  # ttl = -2 khi không có khoá


async def record_failure(username: str, ip: str) -> None:
    s = get_settings()
    if not s.login_throttle_enabled:
        return
    user_scope, ip_scope = _scopes(username, ip)
    try:
        redis = get_redis()
        for scope, limit in ((user_scope, s.login_max_failures), (ip_scope, s.login_ip_max_failures)):
            key = f"login:fail:{scope}"
            count = await redis.incr(key)
            if count == 1:
                await redis.expire(key, s.login_window_seconds)
            if count >= limit:
                await redis.set(f"login:lock:{scope}", "1", ex=s.login_lockout_seconds)
                await redis.delete(key)
                logger.warning("login_locked", extra={"scope": scope.split(":", 1)[0], "ip": ip})
    except Exception:  # noqa: BLE001 - fail-open
        logger.warning("login_throttle_redis_error", exc_info=True)


async def reset(username: str, ip: str) -> None:
    """Đăng nhập thành công: xoá bộ đếm của (username, IP). Bộ đếm theo IP giữ nguyên."""
    if not get_settings().login_throttle_enabled:
        return
    try:
        await get_redis().delete(f"login:fail:{_scopes(username, ip)[0]}")
    except Exception:  # noqa: BLE001 - fail-open
        logger.warning("login_throttle_redis_error", exc_info=True)
