"""JWT + băm mật khẩu."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()


# Hash hợp lệ (cùng cost với hash_password) để verify luôn tốn thời gian bcrypt thật
# khi username không tồn tại -> không lộ thông tin qua thời gian phản hồi.
DUMMY_PASSWORD_HASH = hash_password("dummy-password-for-timing-equalization")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode()[:72], password_hash.encode())
    except ValueError:
        return False


def create_access_token(user_id: uuid.UUID, role: str, extra: dict[str, Any] | None = None) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "role": role,
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": now + timedelta(minutes=s.access_token_expire_minutes),
        **(extra or {}),
    }
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    s = get_settings()
    try:
        return jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
    except jwt.ExpiredSignatureError as e:
        raise UnauthorizedError("Phiên đăng nhập đã hết hạn") from e
    except jwt.PyJWTError as e:
        raise UnauthorizedError("Token không hợp lệ") from e
