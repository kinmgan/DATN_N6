from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.api.schemas import ORMModel
from app.core.enums import AssignmentStatus, DocumentProcessingStatus, WorkspaceStatus

DocumentScopeLiteral = Literal["WORKSPACE", "KNOWLEDGE"]
OcrMediaKindLiteral = Literal["pdf", "image", "other"]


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


class OcrSummaryOut(BaseModel):
    """Tóm tắt chất lượng OCR của cả tài liệu (cột `document_contents.ocr_summary`)."""

    confidence: float | None = None  # None: không có trang OCR nào
    page_count: int
    ocr_pages: int
    rotated_pages: list[int] = Field(default_factory=list)
    review_pages: list[int] = Field(default_factory=list)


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
    ocr_summary: OcrSummaryOut | None = None  # None: chưa có dữ liệu chất lượng, không phải "đạt"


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


class OcrTableCellOut(BaseModel):
    row: int
    col: int
    row_span: int = 1
    col_span: int = 1
    text: str
    bbox: dict[str, float] | None = None


class OcrTableOut(BaseModel):
    n_rows: int
    n_cols: int
    source: str
    cells: list[OcrTableCellOut] = Field(default_factory=list)


class OcrBlockOut(BaseModel):
    block_id: str
    type: str  # "text" | "table"
    paragraph_index: int
    source: str
    text: str  # với bảng: Markdown của bảng
    confidence: float | None = None
    bbox_norm: list[float] | None = None  # [x0, y0, x1, y1] trong khoảng 0..1 theo trang gốc
    table: OcrTableOut | None = None


class OcrPageOut(BaseModel):
    """Một trang kết quả OCR. Các trường chất lượng là None với dữ liệu trước schema 1.1."""

    page_number: int
    width: float | None = None
    height: float | None = None
    extraction: str  # "text_layer" | "ocr" | "plain" | "word" | "skipped"
    warnings: list[str] = Field(default_factory=list)
    rotation_applied: int | None = None
    confidence: float | None = None
    kept_lines: int | None = None
    dropped_lines: int | None = None
    needs_review: bool | None = None
    review_reasons: list[str] | None = None
    blocks: list[OcrBlockOut] = Field(default_factory=list)


class WorkspaceDocumentOcrPageResponse(BaseModel):
    content_id: uuid.UUID
    available: bool  # False: tài liệu chưa có kết quả trích xuất chi tiết
    media_kind: OcrMediaKindLiteral  # "other" (Word/text) không có trang gốc để xem song song
    review_confidence_threshold: float  # khối có điểm thấp hơn thì giao diện đánh dấu
    ocr_summary: OcrSummaryOut | None = None  # nhãn từng trang trong danh sách chọn trang
    schema_version: str | None = None
    page_count: int | None = None
    page: OcrPageOut | None = None
