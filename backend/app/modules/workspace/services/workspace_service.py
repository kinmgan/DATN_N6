from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import UserRole, WorkspaceStatus
from app.core.exceptions import ForbiddenError, NotFoundError
from app.modules.identity.models import User
from app.modules.workspace.models import Workspace
from app.modules.workspace.repositories.workspace_repository import (
    SourceDocumentRepository,
    WorkspaceAssignmentRepository,
    WorkspaceRepository,
)


class WorkspaceService:
    def __init__(self, session: AsyncSession):
        self.workspaces = WorkspaceRepository(session)
        self.assignments = WorkspaceAssignmentRepository(session)
        self.source_documents = SourceDocumentRepository(session)

    async def assert_access(self, user: User, workspace_id: uuid.UUID, *, allow_admin: bool = False) -> Workspace:
        """NFR-002: chuyên viên chỉ vào workspace được phân công; workspace CLOSED thì không ai truy cập.

        `allow_admin=True` cho các API quản trị (phân công, xem danh sách...).
        """
        ws = await self.workspaces.get(workspace_id)
        if ws is None:
            raise NotFoundError("Workspace không tồn tại")
        if ws.status == WorkspaceStatus.CLOSED:
            raise ForbiddenError("Hồ sơ đã đóng, không còn quyền truy cập")
        if user.role == UserRole.ADMIN:
            if allow_admin:
                return ws
            raise ForbiddenError("Quản trị viên không thao tác thẩm định trong workspace")
        if await self.assignments.get_active(workspace_id, user.user_id) is None:
            raise ForbiddenError("Bạn không được phân công workspace này")
        return ws

    async def list_for_user(self, user: User) -> list[Workspace]:
        return await self.workspaces.list_assigned_to_analyst(user.user_id)

    # TODO(ban): UC-02 tạo workspace, phân công/thu hồi, đồng bộ source_documents (UC-05b)...
