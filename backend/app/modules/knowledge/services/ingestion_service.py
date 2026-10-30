from __future__ import annotations

import logging
import uuid

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import DocumentProcessingStatus
from app.infrastructure.document_processing import (
    Embedder,
    OcrEngine,
    chunk_blocks,
    get_embedder,
    get_ocr_engine,
)
from app.infrastructure.storage import StorageClient, get_storage
from app.modules.knowledge.models import DocumentChunk, DocumentContent
from app.modules.knowledge.repositories.knowledge_repository import (
    DocumentChunkRepository,
    DocumentContentRepository,
)

logger = logging.getLogger(__name__)


class IngestionService:
    """Pipeline OCR -> chunk -> embed -> lưu `document_chunks`. Idempotent (chạy lại an toàn)."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        storage: StorageClient | None = None,
        ocr: OcrEngine | None = None,
        embedder: Embedder | None = None,
    ):
        self.session = session
        self.contents = DocumentContentRepository(session)
        self.chunks = DocumentChunkRepository(session)
        self.storage = storage or get_storage()
        self.ocr = ocr or get_ocr_engine()
        self.embedder = embedder or get_embedder()

    async def ingest(self, content_id: uuid.UUID) -> int:
        """Trả số chunk đã lập chỉ mục."""
        s = get_settings()
        content = await self.contents.get_or_raise(content_id)
        data = await self.storage.get_object(content.raw_storage_uri)

        result = await self.ocr.extract(data, content.mime_type)
        text_uri = await self.storage.put_object(
            f"ocr/{content_id}.txt", result.full_text.encode("utf-8"), "text/plain; charset=utf-8"
        )
        content.page_count = result.page_count
        content.text_ocr_uri = text_uri
        content.status = DocumentProcessingStatus.TEXT_EXTRACTED
        await self.session.flush()

        pieces = chunk_blocks(result.blocks, max_chars=s.chunk_max_chars, overlap_chars=s.chunk_overlap_chars)
        vectors = await self.embedder.embed([p.text for p in pieces]) if pieces else []
        rows = [
            DocumentChunk(
                content_id=content_id,
                chunk_text=p.text,
                page_number=p.page_number,
                paragraph_index=p.paragraph_index,
                bounding_boxes=p.bounding_boxes,
                embedding=v,
                embedding_model=self.embedder.model_name,
                embedding_dim=len(v),
            )
            for p, v in zip(pieces, vectors, strict=True)
        ]
        await self.chunks.replace_for_content(content_id, rows)
        content.status = DocumentProcessingStatus.INDEXED
        await self.session.flush()
        logger.info("ingest_done", extra={"content_id": str(content_id), "chunks": len(rows)})
        return len(rows)

    async def mark_failed(self, content_id: uuid.UUID) -> None:
        """Gọi trong session MỚI sau khi ingest lỗi (transaction cũ đã rollback)."""
        await self.session.execute(
            update(DocumentContent)
            .where(DocumentContent.content_id == content_id)
            .values(status=DocumentProcessingStatus.FAILED)
        )
