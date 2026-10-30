from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import UnauthorizedError
from app.core.security import create_access_token, decode_access_token, verify_password
from app.modules.identity.models import User
from app.modules.identity.repositories.user_repository import UserRepository


class AuthService:
    def __init__(self, session: AsyncSession):
        self.users = UserRepository(session)

    async def login(self, username: str, password: str) -> tuple[str, User]:
        user = await self.users.get_by_username(username)
        # verify luôn chạy để tránh lộ thông tin qua thời gian phản hồi
        ok = verify_password(password, user.password_hash if user else "$2b$12$invalidinvalidinvalidinvalidinvalidinvalidinvalidinvali")
        if not user or not ok or not user.is_active:
            raise UnauthorizedError("Sai tên đăng nhập hoặc mật khẩu")
        return create_access_token(user.user_id, user.role.value), user

    async def authenticate_token(self, token: str) -> User:
        payload = decode_access_token(token)
        user = await self.users.get(uuid.UUID(payload["sub"]))
        if not user or not user.is_active:
            raise UnauthorizedError("Tài khoản không tồn tại hoặc đã bị khoá")
        return user
