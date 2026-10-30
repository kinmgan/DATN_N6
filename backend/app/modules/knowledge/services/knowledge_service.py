from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.document_processing import Embedder, get_embedder
from app.modules.knowledge.repositories.knowledge_repository import (
    ChunkHit,
    DocumentChunkRepository,
    KnowledgeCategoryRepository,
    KnowledgeDocumentRepository,
    KnowledgeDocumentVersionRepository,
)


class KnowledgeService:
    def __init__(self, session: AsyncSession, embedder: Embedder | None = None):
        self.categories = KnowledgeCategoryRepository(session)
        self.documents = KnowledgeDocumentRepository(session)
        self.versions = KnowledgeDocumentVersionRepository(session)
        self.chunks = DocumentChunkRepository(session)
        self._embedder = embedder

    async def search(
        self, query: str, *, content_ids: Sequence[uuid.UUID] | None = None, top_k: int = 8
    ) -> list[ChunkHit]:
        """Tìm kiếm ngữ nghĩa. Agent/tool dùng hàm này; truyền `content_ids` để giới hạn phạm vi
        (vd. các content của workspace, hoặc các version đang hiệu lực của kho tri thức)."""
        embedder = self._embedder or get_embedder()
        [vec] = await embedder.embed([query])
        return await self.chunks.search(vec, content_ids=content_ids, top_k=top_k)

    # TODO(ban): UC-03 CRUD danh mục/tài liệu/phiên bản; lọc version theo effective_date/expiry_date.
