from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.api.schemas import ORMModel
from app.core.enums import DocumentProcessingStatus


class KnowledgeCategoryOut(ORMModel):
    knowledge_category_id: uuid.UUID
    title: str
    created_at: datetime


class KnowledgeCategoryWithCountOut(KnowledgeCategoryOut):
    document_count: int = 0


class KnowledgeCategoryCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)


class KnowledgeCategoryUpdateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)


class KnowledgeCategoryListResponse(BaseModel):
    items: list[KnowledgeCategoryWithCountOut]
    total: int
    offset: int
    limit: int


class KnowledgeDocumentOut(ORMModel):
    doc_id: uuid.UUID
    knowledge_category_id: uuid.UUID


class KnowledgeDocumentUpdateRequest(BaseModel):
    knowledge_category_id: uuid.UUID


class KnowledgeDocumentVersionOut(ORMModel):
    version_id: uuid.UUID
    knowledge_document_id: uuid.UUID
    content_id: uuid.UUID
    version_number: int
    title: str
    effective_date: date | None
    expiry_date: date | None
    updated_at: datetime


class KnowledgeVersionUpdateRequest(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=500)
    effective_date: date | None = None
    expiry_date: date | None = None


class DocumentContentOut(ORMModel):
    content_id: uuid.UUID
    content_hash: str
    mime_type: str
    file_size_bytes: int
    page_count: int | None
    created_at: datetime
    status: DocumentProcessingStatus


class KnowledgeVersionDetailOut(KnowledgeDocumentVersionOut):
    content: DocumentContentOut


class KnowledgeDocumentListItemOut(ORMModel):
    doc_id: uuid.UUID
    knowledge_category_id: uuid.UUID
    category_title: str
    latest_version: KnowledgeVersionDetailOut | None = None
    version_count: int = 0


class KnowledgeDocumentDetailOut(ORMModel):
    doc_id: uuid.UUID
    knowledge_category_id: uuid.UUID
    category_title: str
    versions: list[KnowledgeVersionDetailOut]


class KnowledgeDocumentListResponse(BaseModel):
    items: list[KnowledgeDocumentListItemOut]
    total: int
    offset: int
    limit: int


class DocumentChunkOut(ORMModel):
    chunk_id: uuid.UUID
    content_id: uuid.UUID
    chunk_text: str
    page_number: int | None
    paragraph_index: int | None
    bounding_boxes: list | dict | None


class KnowledgeSearchHitOut(BaseModel):
    chunk_id: uuid.UUID
    content_id: uuid.UUID
    doc_id: uuid.UUID | None = None
    version_id: uuid.UUID | None = None
    document_title: str | None = None
    chunk_text: str
    page_number: int | None = None
    distance: float


class KnowledgeSearchResponse(BaseModel):
    query: str
    items: list[KnowledgeSearchHitOut]
