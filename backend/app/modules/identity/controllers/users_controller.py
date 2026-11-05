"""Controller CRUD quản lý tài khoản người dùng (Admin only)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.core.enums import UserRole
from app.infrastructure.database import get_session
from app.modules.identity.dtos.users import (
    UserCreateRequest,
    UserListResponse,
    UserResetPasswordRequest,
    UsersOut,
    UserUpdateRequest,
)
from app.modules.identity.models import User
from app.modules.identity.services.users_service import UsersService

router = APIRouter(prefix="/admin/users", tags=["users"])


def _svc(session: AsyncSession = Depends(get_session)) -> UsersService:
    return UsersService(session)


# ── GET /admin/users ──────────────────────────────────────────────────────────

@router.get("", response_model=UserListResponse)
async def list_users(
    role: UserRole | None = Query(None, description="Lọc theo role (ADMIN | ANALYST)"),
    is_active: bool | None = Query(None, description="Lọc theo trạng thái"),
    search: str | None = Query(None, description="Tìm theo username hoặc email"),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    # _admin: User = Depends(require_admin),
    svc: UsersService = Depends(_svc),
):
    items, total = await svc.list_users(
        role=role, is_active=is_active, search=search, offset=offset, limit=limit
    )
    return UserListResponse(
        items=[UsersOut.model_validate(u) for u in items],
        total=total,
        offset=offset,
        limit=limit,
    )


# ── GET /admin/users/{user_id} ────────────────────────────────────────────────

@router.get("/{user_id}", response_model=UsersOut)
async def get_user(
    user_id: uuid.UUID,
    _admin: User = Depends(require_admin),
    svc: UsersService = Depends(_svc),
):
    return await svc.get_user(user_id)


# ── POST /admin/users ─────────────────────────────────────────────────────────

@router.post("", response_model=UsersOut, status_code=201)
async def create_user(
    body: UserCreateRequest,
    # _admin: User = Depends(require_admin),
    svc: UsersService = Depends(_svc),
):
    user = await svc.create_user(
        username=body.username,
        email=body.email,
        password=body.password,
        role=body.role,
    )
    return user


# ── PATCH /admin/users/{user_id} ──────────────────────────────────────────────

@router.patch("/{user_id}", response_model=UsersOut)
async def update_user(
    user_id: uuid.UUID,
    body: UserUpdateRequest,
    # admin: User = Depends(require_admin),
    svc: UsersService = Depends(_svc),
):
    user = await svc.update_user(
        user_id,
        email=body.email,
        role=body.role,
        is_active=body.is_active,
        actor=admin,
    )
    return user


# ── POST /admin/users/{user_id}/reset-password ────────────────────────────────

@router.post("/{user_id}/reset-password", response_model=UsersOut)
async def reset_password(
    user_id: uuid.UUID,
    body: UserResetPasswordRequest,
    # _admin: User = Depends(require_admin),
    svc: UsersService = Depends(_svc),
):
    return await svc.reset_password(user_id, new_password=body.new_password)


# ── DELETE /admin/users/{user_id} ─────────────────────────────────────────────

@router.delete("/{user_id}", status_code=204)
async def delete_user(
    user_id: uuid.UUID,
    # admin: User = Depends(require_admin),
    svc: UsersService = Depends(_svc),
):
    await svc.delete_user(user_id, actor=admin)

