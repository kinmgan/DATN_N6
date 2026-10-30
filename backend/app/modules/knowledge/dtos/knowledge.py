from __future__ import annotations

import uuid
from datetime import date, datetime

from app.api.schemas import ORMModel
from app.core.enums import DocumentProcessingStatus


class KnowledgeCategoryOut(ORMModel):
    knowledge_category_id: uuid.UUID
    title: str
    created_at: datetime


class KnowledgeDocumentOut(ORMModel):
    doc_id: uuid.UUID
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


class DocumentContentOut(ORMModel):
    content_id: uuid.UUID
    content_hash: str
    mime_type: str
    file_size_bytes: int
    page_count: int | None
    created_at: datetime
    status: DocumentProcessingStatus


class DocumentChunkOut(ORMModel):
    chunk_id: uuid.UUID
    content_id: uuid.UUID
    chunk_text: str
    page_number: int | None
    paragraph_index: int | None
    bounding_boxes: list | dict | None
