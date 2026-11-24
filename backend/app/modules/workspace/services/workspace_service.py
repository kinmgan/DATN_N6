from __future__ import annotations

import logging
import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import (
    ApplicationStatus,
    AssignmentStatus,
    DocumentProcessingStatus,
    UserRole,
    WorkspaceStatus,
)
from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.infrastructure.redis import (
    clear_document_error,
    enqueue_job_payload,
    publish_workspace_event,
    set_workspace_sync_state,
)
from app.modules.credit.models import CreditApplication
from app.modules.identity.models import User
from app.modules.knowledge.models import DocumentContent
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
            raise ForbiddenError("Không gian làm việc chưa sẵn sàng, tài liệu đang được chuẩn bị")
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
            analyst_user = await self.session.get(User, analyst_id)
            if analyst_user is None:
                raise NotFoundError("Chuyên viên được phân công không tồn tại")
            if analyst_user.role != UserRole.ANALYST or not analyst_user.is_active:
                raise BadRequestError(
                    "Tài khoản được phân công phải có vai trò ANALYST và đang hoạt động"
                )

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
        from app.workers.schemas import SyncDmsPayload

        try:
            await set_workspace_sync_state(
                ws.workspace_id,
                {
                    "workspace_id": str(ws.workspace_id),
                    "application_id": str(application.application_id),
                    "step": "Đang khởi tạo và đồng bộ tài liệu...",
                    "error_message": None,
                },
            )
            await enqueue_job_payload(
                SyncDmsPayload(
                    workspace_id=ws.workspace_id,
                    application_id=application.application_id,
                    triggered_by=admin_id,
                )
            )
            logger.info("enqueued_sync_dms_for_workspace", extra={"workspace_id": str(ws.workspace_id)})
        except Exception as e:
            err_msg = "Hệ thống xử lý tài liệu đang bận hoặc gián đoạn kết nối. Vui lòng thử lại sau."
            await set_workspace_sync_state(
                ws.workspace_id,
                {
                    "workspace_id": str(ws.workspace_id),
                    "application_id": str(application.application_id),
                    "step": "Tạm dừng xử lý",
                    "error_message": err_msg,
                },
            )
            logger.warning("enqueue_worker_task_failed", extra={"workspace_id": str(ws.workspace_id), "error": str(e)})

        return ws, application.status

    async def retry_workspace_processing(
        self,
        *,
        workspace: Workspace,
        admin_id: uuid.UUID,
        doc_id: uuid.UUID | None = None,
    ) -> str:
        """Kích hoạt chạy lại (Retry / Re-sync) cho toàn bộ Workspace hoặc 1 tài liệu bị lỗi."""
        from app.workers.schemas import IngestDocumentPayload, SyncDmsPayload

        if workspace.status == WorkspaceStatus.CLOSED:
            raise BadRequestError("Hồ sơ đã đóng, không thể xử lý lại")

        if doc_id is not None:
            source_doc = await self.session.scalar(
                select(SourceDocument).where(
                    SourceDocument.doc_id == doc_id,
                    SourceDocument.application_id == workspace.credit_application_id,
                )
            )
            if not source_doc:
                raise NotFoundError("Tài liệu nguồn không tồn tại trong hồ sơ này")

            if source_doc.workspace_id is None:
                source_doc.workspace_id = workspace.workspace_id
            await clear_document_error(source_doc.doc_id)

            if source_doc.content_id is not None:
                await clear_document_error(source_doc.content_id)
                await self.session.execute(
                    update(DocumentContent)
                    .where(DocumentContent.content_id == source_doc.content_id)
                    .values(status=DocumentProcessingStatus.PENDING)
                )
                await self.session.flush()
                try:
                    await enqueue_job_payload(
                        IngestDocumentPayload(content_id=source_doc.content_id, force=True)
                    )
                except Exception as e:
                    logger.warning(
                        "retry_ingest_enqueue_failed",
                        extra={"content_id": str(source_doc.content_id), "error": str(e)},
                    )
                    raise BadRequestError(
                        "Không thể kích hoạt xử lý lại tài liệu lúc này. Vui lòng thử lại sau."
                    ) from e
                return f"Đã yêu cầu xử lý lại tài liệu '{source_doc.doc_title}'."

        # Retry toàn bộ hồ sơ (hoặc tài liệu chưa tải được từ DMS)
        cids = list(
            (
                await self.session.scalars(
                    select(SourceDocument.content_id).where(
                        SourceDocument.application_id == workspace.credit_application_id,
                        SourceDocument.content_id.is_not(None),
                    )
                )
            ).all()
        )
        if cids:
            await self.session.execute(
                update(DocumentContent)
                .where(
                    DocumentContent.content_id.in_(cids),
                    DocumentContent.status == DocumentProcessingStatus.FAILED,
                )
                .values(status=DocumentProcessingStatus.PENDING)
            )
            for cid in cids:
                if cid:
                    await clear_document_error(cid)
        await self.session.flush()

        await set_workspace_sync_state(
            workspace.workspace_id,
            {
                "workspace_id": str(workspace.workspace_id),
                "application_id": str(workspace.credit_application_id),
                "step": "Đang đồng bộ và xử lý lại tài liệu...",
                "error_message": None,
            },
        )
        await publish_workspace_event(
            {
                "type": "workspace_progress",
                "workspace_id": str(workspace.workspace_id),
                "application_id": str(workspace.credit_application_id),
                "workspace_status": workspace.status.value,
                "step": "Đang đồng bộ và xử lý lại tài liệu...",
            }
        )
        try:
            await enqueue_job_payload(
                SyncDmsPayload(
                    workspace_id=workspace.workspace_id,
                    application_id=workspace.credit_application_id,
                    triggered_by=admin_id,
                    force=True,
                )
            )
        except Exception as e:
            err_msg = "Hệ thống xử lý tài liệu đang bận hoặc gián đoạn kết nối. Vui lòng thử lại sau."
            await set_workspace_sync_state(
                workspace.workspace_id,
                {
                    "workspace_id": str(workspace.workspace_id),
                    "application_id": str(workspace.credit_application_id),
                    "step": "Tạm dừng xử lý",
                    "error_message": err_msg,
                },
            )
            raise BadRequestError(err_msg) from e
        return "Đã bắt đầu xử lý lại tài liệu hồ sơ."
