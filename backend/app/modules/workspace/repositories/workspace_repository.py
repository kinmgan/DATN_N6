from __future__ import annotations

import uuid

from sqlalchemy import select

from app.core.enums import AssignmentStatus
from app.infrastructure.base_repository import BaseRepository
from app.modules.workspace.models import SourceDocument, Workspace, WorkspaceAssignment


class WorkspaceRepository(BaseRepository[Workspace]):
    model = Workspace

    async def get_by_application(self, application_id: uuid.UUID) -> Workspace | None:
        return await self.session.scalar(
            select(Workspace).where(Workspace.credit_application_id == application_id)
        )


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
