"""FastAPI dependencies dùng chung.

get_db_session đã sẵn sàng. Các dependency phân quyền (RBAC / workspace) là LOGIC NGHIỆP VỤ
nên chỉ để khung chữ ký - bạn tự implement theo mục 3 trong context.md.
"""
from collections.abc import Callable
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import UserRole
from app.infrastructure.database import get_session

DbSession = Annotated[AsyncSession, Depends(get_session)]


async def get_current_user(session: DbSession):  # -> User
    """TODO: đọc JWT (Authorization: Bearer), nạp User, kiểm tra is_active."""
    raise NotImplementedError


def require_role(*roles: UserRole) -> Callable:
    """TODO: dependency factory kiểm tra role của current user."""
    raise NotImplementedError


async def require_workspace_access(workspace_id: UUID, session: DbSession):
    """TODO (NFR-002): workspace.status != CLOSED và tồn tại assignment ASSIGNED của analyst; sai => 403."""
    raise NotImplementedError
