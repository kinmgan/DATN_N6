"""Dependency dùng chung: xác thực, phân quyền vai trò, quyền theo workspace (NFR-002)."""

from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import UserRole
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.infrastructure.database import get_session
from app.modules.identity.models import User
from app.modules.identity.services.auth_service import AuthService
from app.modules.workspace.models import Workspace
from app.modules.workspace.services.workspace_service import WorkspaceService

_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_session),
) -> User:
    if creds is None:
        raise UnauthorizedError("Thiếu token xác thực")
    return await AuthService(session).authenticate_token(creds.credentials)


def require_role(*roles: UserRole) -> Callable[..., User]:
    async def _dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise ForbiddenError("Không đủ quyền thực hiện thao tác này")
        return user

    return _dep


require_admin = require_role(UserRole.ADMIN)
require_analyst = require_role(UserRole.ANALYST)


async def require_workspace_access(
    workspace_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Workspace:
    """Chuyên viên phải được phân công và workspace chưa đóng."""
    return await WorkspaceService(session).assert_access(user, workspace_id)


async def require_workspace_read_access(
    workspace_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Workspace:
    """Như `require_workspace_access` nhưng cho phép hồ sơ đã đóng (API đọc của trang thẩm định)."""
    return await WorkspaceService(session).assert_access(user, workspace_id, allow_closed=True)


async def require_workspace_access_or_admin(
    workspace_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Workspace:
    return await WorkspaceService(session).assert_access(user, workspace_id, allow_admin=True)
