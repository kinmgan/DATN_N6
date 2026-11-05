from __future__ import annotations

import logging
import uuid

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import ApplicationStatus, AssignmentStatus, UserRole, WorkspaceStatus
from app.core.exceptions import ForbiddenError, NotFoundError
from app.modules.credit.models import CreditApplication
from app.modules.identity.models import User
from app.modules.workspace.models import SourceDocument, Workspace, WorkspaceAssignment
from app.modules.workspace.repositories.workspace_repository import (
    SourceDocumentRepository,
    WorkspaceAssignmentRepository,
    WorkspaceRepository,
)

logger = logging.getLogger(__name__)


class WorkspaceService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.workspaces = WorkspaceRepository(session)
        self.assignments = WorkspaceAssignmentRepository(session)
        self.source_documents = SourceDocumentRepository(session)

    async def assert_access(self, user: User, workspace_id: uuid.UUID, *, allow_admin: bool = False) -> Workspace:
        """NFR-002: chuyên viên chỉ vào workspace được phân công; workspace CLOSED thì không ai truy cập.
        Đồng thời workspace phải ở trạng thái READY (sau khi worker hoàn tất) mới cho phép thao tác thẩm định.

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
        if ws.status != WorkspaceStatus.READY:
            raise ForbiddenError("Không gian làm việc chưa sẵn sàng (đang trong quá trình chuẩn bị tài liệu bởi worker)")
        if await self.assignments.get_active(workspace_id, user.user_id) is None:
            raise ForbiddenError("Bạn không được phân công workspace này")
        return ws

    async def list_for_user(self, user: User) -> list[Workspace]:
        return await self.workspaces.list_assigned_to_analyst(user.user_id)

    async def create_workspace_for_application(
        self,
        application: CreditApplication,
        title: str,
        admin_id: uuid.UUID,
        analyst_id: uuid.UUID | None = None,
    ) -> tuple[Workspace, ApplicationStatus]:
    
        ws = await self.workspaces.get_by_application(application.application_id)
        if not ws:
            ws = Workspace(
                credit_application_id=application.application_id,
                title=title,
                status=WorkspaceStatus.CREATED,
            )
            
            ws = await self.workspaces.save_workspace(ws)

        application.status = ApplicationStatus.IN_PROCESSING

        # Phân công chuyên viên (nếu có)
        if analyst_id is not None:
            current_assignments = await self.assignments.list(
                where=[
                    WorkspaceAssignment.workspace_id == ws.workspace_id,
                    WorkspaceAssignment.status == AssignmentStatus.ASSIGNED,
                ]
            )
            for ca in current_assignments:
                ca.status = AssignmentStatus.REVOKED

            new_assign = WorkspaceAssignment(
                workspace_id=ws.workspace_id,
                admin_id=admin_id,
                analyst_id=analyst_id,
                status=AssignmentStatus.ASSIGNED,
            )
            await self.assignments.add(new_assign, flush=True)

        # Gán workspace_id cho source_documents
        await self.session.execute(
            update(SourceDocument)
            .where(
                SourceDocument.application_id == application.application_id,
                SourceDocument.workspace_id.is_(None),
            )
            .values(workspace_id=ws.workspace_id)
        )

        # Đẩy task qua ARQ Worker (sync_dms) để xử lý tài liệu -> chuyển sang READY
        try:
            from app.infrastructure.redis import enqueue_job_payload
            from app.workers.schemas import SyncDmsPayload

            await enqueue_job_payload(
                SyncDmsPayload(
                    workspace_id=ws.workspace_id,
                    application_id=application.application_id,
                    triggered_by=admin_id,
                )
            )
            logger.info("enqueued_sync_dms_for_workspace", extra={"workspace_id": str(ws.workspace_id)})
        except Exception as e:
            logger.warning("enqueue_worker_task_failed", extra={"workspace_id": str(ws.workspace_id), "error": str(e)})

        
        return ws, application.status
