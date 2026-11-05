from __future__ import annotations

import uuid
from datetime import datetime

from app.api.schemas import ORMModel
from app.core.enums import AssignmentStatus, WorkspaceStatus


class WorkspaceOut(ORMModel):
    workspace_id: uuid.UUID
    credit_application_id: uuid.UUID
    title: str
    status: WorkspaceStatus
    created_at: datetime


class WorkspaceAssignmentOut(ORMModel):
    assignment_id: uuid.UUID
    workspace_id: uuid.UUID
    admin_id: uuid.UUID
    analyst_id: uuid.UUID
    assigned_at: datetime
    unassigned_at: datetime | None
    status: AssignmentStatus


class SourceDocumentOut(ORMModel):
    doc_id: uuid.UUID
    application_id: uuid.UUID
    workspace_id: uuid.UUID | None
    content_id: uuid.UUID | None
    doc_title: str
    document_type: str | None
    source_url: str
    synced_at: datetime
