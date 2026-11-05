"""Service quản lý tài khoản người dùng (CRUD)."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import UserRole
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.security import hash_password
from app.modules.identity.models import User
from app.modules.identity.repositories.user_repository import UserRepository


class UsersService:
    def __init__(self, session: AsyncSession):
        self.users = UserRepository(session)

    # ── List / Read ──────────────────────────────────────────────────────────

    async def list_users(
        self,
        *,
        role: UserRole | None = None,
        is_active: bool | None = None,
        search: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[User], int]:
        """Trả về (danh sách user, tổng số bản ghi) theo bộ lọc."""
        from sqlalchemy import or_

        where: list = []
        if role is not None:
            where.append(User.role == role)
        if is_active is not None:
            where.append(User.is_active == is_active)
        if search:
            pattern = f"%{search}%"
            where.append(or_(User.username.ilike(pattern), User.email.ilike(pattern)))

        total = await self.users.count(where=where)
        items = await self.users.list(
            where=where,
            order_by=[User.created_at.desc()],
            offset=offset,
            limit=limit,
        )
        return items, total

    async def get_user(self, user_id: uuid.UUID) -> User:
        return await self.users.get_or_raise(user_id)

    # ── Create ───────────────────────────────────────────────────────────────

    async def create_user(
        self,
        *,
        username: str,
        email: str,
        password: str,
        role: UserRole,
    ) -> User:
        """Tạo tài khoản mới - kiểm tra trùng username / email."""
        if await self.users.get_by_username(username):
            raise ConflictError(f"Username '{username}' đã tồn tại")
        if await self.users.get_by_email(email):
            raise ConflictError(f"Email '{email}' đã được đăng ký")

        return await self.users.create(
            username=username,
            email=email,
            password_hash=hash_password(password),
            role=role,
            is_active=True,
        )

    # ── Update ───────────────────────────────────────────────────────────────

    async def update_user(
        self,
        user_id: uuid.UUID,
        *,
        email: str | None = None,
        role: UserRole | None = None,
        is_active: bool | None = None,
        actor: User,
    ) -> User:
        """Cập nhật thông tin user - Admin không thể tự vô hiệu hóa / đổi role của chính mình."""
        user = await self.users.get_or_raise(user_id)

        if actor.user_id == user_id:
            if is_active is False:
                raise ForbiddenError("Admin không thể tự vô hiệu hóa tài khoản của chính mình")
            if role is not None and role != actor.role:
                raise ForbiddenError("Admin không thể đổi role của chính mình")

        updates: dict = {}
        if email is not None:
            existing = await self.users.get_by_email(email)
            if existing and existing.user_id != user_id:
                raise ConflictError(f"Email '{email}' đã được đăng ký bởi tài khoản khác")
            updates["email"] = email
        if role is not None:
            updates["role"] = role
        if is_active is not None:
            updates["is_active"] = is_active

        if not updates:
            return user

        return await self.users.update(user, **updates)

    # ── Reset password ────────────────────────────────────────────────────────

    async def reset_password(self, user_id: uuid.UUID, *, new_password: str) -> User:
        """Admin đặt lại mật khẩu cho user bất kỳ."""
        user = await self.users.get_or_raise(user_id)
        return await self.users.update(user, password_hash=hash_password(new_password))

    # ── Delete ────────────────────────────────────────────────────────────────

    async def delete_user(self, user_id: uuid.UUID, *, actor: User) -> None:
        """Xóa vĩnh viễn user. Admin không thể tự xóa chính mình."""
        if actor.user_id == user_id:
            raise ForbiddenError("Admin không thể tự xóa tài khoản của chính mình")
        user = await self.users.get_or_raise(user_id)
        await self.users.delete(user)

