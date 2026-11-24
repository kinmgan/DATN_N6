from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.api.schemas import ORMModel
from app.core.enums import AssignmentStatus, DocumentProcessingStatus, WorkspaceStatus

DocumentScopeLiteral = Literal["WORKSPACE", "KNOWLEDGE"]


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


class WorkspaceDocumentItemOut(ORMModel):
    doc_id: uuid.UUID
    content_id: uuid.UUID | None = None
    doc_title: str
    document_type: str | None = None
    source_scope: DocumentScopeLiteral
    mime_type: str | None = None
    file_size_bytes: int | None = None
    page_count: int | None = None
    status: DocumentProcessingStatus | None = None
    version_number: int | None = None
    effective_date: str | None = None
    synced_at: datetime | None = None


class WorkspaceDocumentListResponse(BaseModel):
    workspace_id: uuid.UUID
    workspace_documents: list[WorkspaceDocumentItemOut] = Field(default_factory=list)
    knowledge_documents: list[WorkspaceDocumentItemOut] = Field(default_factory=list)


class WorkspaceDocumentSearchHitOut(BaseModel):
    chunk_id: uuid.UUID
    content_id: uuid.UUID
    doc_id: uuid.UUID
    doc_title: str
    document_type: str | None = None
    source_scope: DocumentScopeLiteral
    page_number: int | None = None
    paragraph_index: int | None = None
    chunk_text: str
    bounding_boxes: list[dict[str, Any]] | None = None
    distance: float | None = None


class WorkspaceDocumentSearchResponse(BaseModel):
    query: str
    scope: Literal["all", "workspace", "knowledge"]
    total_found: int
    results: list[WorkspaceDocumentSearchHitOut] = Field(default_factory=list)


class WorkspaceChunkItemOut(ORMModel):
    chunk_id: uuid.UUID
    content_id: uuid.UUID
    page_number: int | None = None
    paragraph_index: int | None = None
    chunk_text: str
    bounding_boxes: list[dict[str, Any]] | None = None


class WorkspaceDocumentChunksOut(BaseModel):
    content_id: uuid.UUID
    doc_id: uuid.UUID
    doc_title: str
    document_type: str | None = None
    source_scope: DocumentScopeLiteral
    mime_type: str | None = None
    page_count: int | None = None
    has_physical_file: bool = True
    chunks: list[WorkspaceChunkItemOut] = Field(default_factory=list)

