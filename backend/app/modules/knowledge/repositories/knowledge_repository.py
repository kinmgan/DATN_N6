from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import delete, func, select

from app.infrastructure.base_repository import BaseRepository
from app.modules.knowledge.models import (
    DocumentChunk,
    DocumentContent,
    KnowledgeCategory,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
)


class DocumentContentRepository(BaseRepository[DocumentContent]):
    model = DocumentContent

    async def get_by_hash(self, content_hash: str) -> DocumentContent | None:
        return await self.session.scalar(select(DocumentContent).where(DocumentContent.content_hash == content_hash))


@dataclass(slots=True)
class ChunkHit:
    chunk: DocumentChunk
    distance: float  # cosine distance, càng nhỏ càng giống


class DocumentChunkRepository(BaseRepository[DocumentChunk]):
    model = DocumentChunk

    async def replace_for_content(self, content_id: uuid.UUID, chunks: Sequence[DocumentChunk]) -> None:
        """Idempotent: xoá chunk cũ của content rồi chèn hàng loạt chunk mới."""
        await self.session.execute(delete(DocumentChunk).where(DocumentChunk.content_id == content_id))
        self.session.add_all(chunks)
        await self.session.flush()

    async def count_for_content(self, content_id: uuid.UUID) -> int:
        stmt = select(func.count()).select_from(DocumentChunk).where(DocumentChunk.content_id == content_id)
        return int(await self.session.scalar(stmt) or 0)

    async def search(
        self, embedding: Sequence[float], *, content_ids: Sequence[uuid.UUID] | None = None, top_k: int = 8
    ) -> list[ChunkHit]:
        """Tìm vector gần nhất (cosine, dùng index HNSW). Lọc theo tập content để giới hạn phạm vi (workspace/tri thức)."""
        dist = DocumentChunk.embedding.cosine_distance(list(embedding))
        stmt = select(DocumentChunk, dist.label("distance")).where(DocumentChunk.embedding.is_not(None))
        if content_ids is not None:
            stmt = stmt.where(DocumentChunk.content_id.in_(list(content_ids)))
        rows = (await self.session.execute(stmt.order_by(dist).limit(top_k))).all()
        return [ChunkHit(chunk=r[0], distance=float(r[1])) for r in rows]


class KnowledgeCategoryRepository(BaseRepository[KnowledgeCategory]):
    model = KnowledgeCategory


class KnowledgeDocumentRepository(BaseRepository[KnowledgeDocument]):
    model = KnowledgeDocument


class KnowledgeDocumentVersionRepository(BaseRepository[KnowledgeDocumentVersion]):
    model = KnowledgeDocumentVersion

    async def latest(self, knowledge_document_id: uuid.UUID) -> KnowledgeDocumentVersion | None:
        return await self.session.scalar(
            select(KnowledgeDocumentVersion)
            .where(KnowledgeDocumentVersion.knowledge_document_id == knowledge_document_id)
            .order_by(KnowledgeDocumentVersion.version_number.desc())
            .limit(1)
        )
