from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import UserRole
from app.infrastructure.database import Base, pg_enum


class User(Base):
    """Bảng `users` - Người dùng hệ thống."""

    __tablename__ = "users"
    __table_args__ = (
        Index(
            "uq_users_external_identity",
            "external_tenant_id",
            "external_object_id",
            unique=True,
            postgresql_where=text("external_object_id IS NOT NULL"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    username: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(pg_enum(UserRole, "user_role"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("TRUE"))
    # SSO Microsoft: định danh bất biến phía Entra ID (cặp tid + oid), điền ở lần đăng nhập SSO đầu tiên.
    auth_provider: Mapped[str] = mapped_column(
        String(20), nullable=False, default="LOCAL", server_default=text("'LOCAL'")
    )
    external_tenant_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    external_object_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
