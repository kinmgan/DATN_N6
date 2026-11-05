"""DTOs dành riêng cho quản lý tài khoản người dùng (CRUD)."""

from __future__ import annotations

import re
import uuid
from datetime import datetime

from pydantic import BaseModel, field_validator

from app.api.schemas import ORMModel
from app.core.enums import UserRole


# ─── Request bodies ────────────────────────────────────────────────────────────

_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class UserCreateRequest(BaseModel):
    """Tạo tài khoản mới - Admin chỉ định role, password rõ ràng."""

    username: str
    email: str
    password: str
    role: UserRole

    @field_validator("username")
    @classmethod
    def username_min_length(cls, v: str) -> str:
        if len(v.strip()) < 3:
            raise ValueError("username phải có ít nhất 3 ký tự")
        return v.strip()

    @field_validator("email")
    @classmethod
    def email_format(cls, v: str) -> str:
        v = v.strip().lower()
        if not _EMAIL_RE.match(v):
            raise ValueError("email không đúng định dạng")
        return v

    @field_validator("password")
    @classmethod
    def password_min_length(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("password phải có ít nhất 8 ký tự")
        return v


class UserUpdateRequest(BaseModel):
    """Cập nhật thông tin - tất cả field đều optional (PATCH semantics)."""

    email: str | None = None
    role: UserRole | None = None
    is_active: bool | None = None

    @field_validator("email")
    @classmethod
    def email_format(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip().lower()
        if not _EMAIL_RE.match(v):
            raise ValueError("email không đúng định dạng")
        return v


class UserResetPasswordRequest(BaseModel):
    """Admin đặt lại mật khẩu cho user."""

    new_password: str

    @field_validator("new_password")
    @classmethod
    def password_min_length(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("new_password phải có ít nhất 8 ký tự")
        return v


# ─── Response bodies ────────────────────────────────────────────────────────────

class UsersOut(ORMModel):
    """Thông tin người dùng trả về (đủ field, không có password_hash)."""

    user_id: uuid.UUID
    username: str
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime


class UserListResponse(BaseModel):
    """Pagination wrapper cho danh sách user."""

    items: list[UsersOut]
    total: int
    offset: int
    limit: int

