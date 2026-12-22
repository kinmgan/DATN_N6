from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import UserRole
from app.core.exceptions import TooManyRequestsError, UnauthorizedError
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.modules.identity.models import User
from app.modules.identity.repositories.user_repository import UserRepository
from app.modules.identity.services import login_throttle
from app.modules.identity.services.token_revocation import (
    invalidate_user_tokens,
    is_token_revoked,
    revoke_token,
)


class AuthService:
    def __init__(self, session: AsyncSession):
        self.users = UserRepository(session)

    async def login(
        self,
        username: str,
        password: str,
        client_ip: str = "unknown",
        expected_role: UserRole | None = None,
    ) -> tuple[str, User]:
        wait = await login_throttle.locked_seconds(username, client_ip)
        if wait:
            minutes = -(-wait // 60)
            raise TooManyRequestsError(
                f"Đăng nhập sai quá nhiều lần, vui lòng thử lại sau {minutes} phút", retry_after=wait
            )
        user = await self.users.get_by_username(username)
        # verify luôn chạy để tránh lộ thông tin qua thời gian phản hồi
        ok = verify_password(password, user.password_hash if user else DUMMY_PASSWORD_HASH)
        role_mismatch = expected_role is not None and user is not None and user.role != expected_role
        if not user or not ok or not user.is_active or role_mismatch:
            await login_throttle.record_failure(username, client_ip)
            raise UnauthorizedError("Sai tên đăng nhập hoặc mật khẩu")
        await login_throttle.reset(username, client_ip)
        return create_access_token(user.user_id, user.role.value), user

    async def authenticate_token(self, token: str) -> User:
        payload = decode_access_token(token)
        if await is_token_revoked(payload):
            raise UnauthorizedError("Phiên đăng nhập đã bị thu hồi, vui lòng đăng nhập lại")
        user = await self.users.get(uuid.UUID(payload["sub"]))
        if not user or not user.is_active:
            raise UnauthorizedError("Tài khoản không tồn tại hoặc đã bị khoá")
        return user

    async def logout(self, token: str) -> None:
        """Thu hồi token hiện tại (denylist theo jti)."""
        await revoke_token(decode_access_token(token))

    async def change_password(self, user: User, current_password: str, new_password: str) -> None:
        if not verify_password(current_password, user.password_hash):
            raise UnauthorizedError("Mật khẩu hiện tại không chính xác")
        await self.users.update(user, password_hash=hash_password(new_password))
        # Mọi token đã phát (kể cả phiên hiện tại) mất hiệu lực: client phải đăng nhập lại.
        await invalidate_user_tokens(user.user_id)
