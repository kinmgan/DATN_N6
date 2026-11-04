from __future__ import annotations

import uuid

from sqlalchemy import select

from app.core.enums import AssignmentStatus
from app.infrastructure.base_repository import BaseRepository
from app.modules.credit.models import Company, CreditApplication
from app.modules.workspace.models import SourceDocument, Workspace, WorkspaceAssignment


class WorkspaceRepository(BaseRepository[Workspace]):
    model = Workspace

    async def get_by_application(self, application_id: uuid.UUID) -> Workspace | None:
        return await self.session.scalar(
            select(Workspace).where(Workspace.credit_application_id == application_id)
        )

    async def save_workspace(self, workspace: Workspace) -> Workspace:
        """Lưu hoặc cập nhật Workspace (khớp Step 24: saveWorkspace)."""
        return await self.add(workspace, flush=True)

    async def list_assigned_workspaces(
        self, analyst_id: uuid.UUID | None = None
    ) -> list[tuple[Workspace, CreditApplication, Company]]:
        """Lấy danh sách Workspace mà Credit Analyst đang được phân công (status = ASSIGNED)."""
        stmt = (
            select(Workspace, CreditApplication, Company)
            .join(CreditApplication, Workspace.credit_application_id == CreditApplication.application_id)
            .join(Company, CreditApplication.company_id == Company.company_id)
            .join(WorkspaceAssignment, WorkspaceAssignment.workspace_id == Workspace.workspace_id)
            .where(WorkspaceAssignment.status == AssignmentStatus.ASSIGNED)
        )
        if analyst_id is not None:
            stmt = stmt.where(WorkspaceAssignment.analyst_id == analyst_id)
        stmt = stmt.order_by(Workspace.created_at.desc())
        return list((await self.session.execute(stmt)).all())

    async def get_workspace_detail(
        self, workspace_id: uuid.UUID
    ) -> tuple[Workspace, CreditApplication, Company, list[SourceDocument]] | None:
        stmt = (
            select(Workspace, CreditApplication, Company)
            .join(CreditApplication, Workspace.credit_application_id == CreditApplication.application_id)
            .join(Company, CreditApplication.company_id == Company.company_id)
            .where(Workspace.workspace_id == workspace_id)
        )
        row = (await self.session.execute(stmt)).first()
        if not row:
            return None
        ws, app, comp = row

        docs = list(
            (
                await self.session.scalars(
                    select(SourceDocument).where(SourceDocument.workspace_id == workspace_id)
                )
            ).all()
        )
        return ws, app, comp, docs


class WorkspaceAssignmentRepository(BaseRepository[WorkspaceAssignment]):
    model = WorkspaceAssignment

    async def get_active(self, workspace_id: uuid.UUID, analyst_id: uuid.UUID) -> WorkspaceAssignment | None:
        return await self.session.scalar(
            select(WorkspaceAssignment).where(
                WorkspaceAssignment.workspace_id == workspace_id,
                WorkspaceAssignment.analyst_id == analyst_id,
                WorkspaceAssignment.status == AssignmentStatus.ASSIGNED,
            )
        )


class SourceDocumentRepository(BaseRepository[SourceDocument]):
    model = SourceDocument

    async def list_by_application(self, application_id: uuid.UUID) -> list[SourceDocument]:
        return await self.list(where=[SourceDocument.application_id == application_id], limit=500)

    async def list_by_workspace(self, workspace_id: uuid.UUID) -> list[SourceDocument]:
        return await self.list(where=[SourceDocument.workspace_id == workspace_id], limit=500)
