from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy import and_, func, or_, select, update

from app.core.enums import DocumentProcessingStatus
from app.core.exceptions import NotFoundError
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

    async def supersede_and_insert(self, content_id: uuid.UUID, chunks: Sequence[DocumentChunk]) -> None:
        """Thay bộ chunk hiện hành của content mà KHÔNG xóa: đánh dấu bản cũ `superseded_at`, rồi chèn bản mới.

        Chunk cũ có thể đang được `citation_references` trỏ tới (dữ liệu lưu vết), nên phải giữ lại.
        """
        await self.session.execute(
            update(DocumentChunk)
            .where(DocumentChunk.content_id == content_id, DocumentChunk.is_current())
            .values(superseded_at=func.now())
        )
        self.session.add_all(chunks)
        await self.session.flush()

    async def count_for_content(self, content_id: uuid.UUID) -> int:
        """Số chunk hiện hành (không tính bản đã bị thay thế)."""
        stmt = (
            select(func.count())
            .select_from(DocumentChunk)
            .where(DocumentChunk.content_id == content_id, DocumentChunk.is_current())
        )
        return int(await self.session.scalar(stmt) or 0)

    async def search(
        self, embedding: Sequence[float], *, content_ids: Sequence[uuid.UUID] | None = None, top_k: int = 8
    ) -> list[ChunkHit]:
        """Tìm vector gần nhất (cosine, dùng index HNSW). Lọc theo tập content để giới hạn phạm vi (workspace/tri thức)."""
        dist = DocumentChunk.embedding.cosine_distance(list(embedding))
        stmt = select(DocumentChunk, dist.label("distance")).where(
            DocumentChunk.embedding.is_not(None), DocumentChunk.is_current()
        )
        if content_ids is not None:
            stmt = stmt.where(DocumentChunk.content_id.in_(list(content_ids)))
        rows = (await self.session.execute(stmt.order_by(dist).limit(top_k))).all()
        return [ChunkHit(chunk=r[0], distance=float(r[1])) for r in rows]


class KnowledgeCategoryRepository(BaseRepository[KnowledgeCategory]):
    model = KnowledgeCategory

    async def get_by_title(self, title: str) -> KnowledgeCategory | None:
        return await self.session.scalar(
            select(KnowledgeCategory).where(func.lower(KnowledgeCategory.title) == title.strip().lower()).limit(1)
        )

    async def count_documents(self, category_id: uuid.UUID) -> int:
        stmt = (
            select(func.count())
            .select_from(KnowledgeDocument)
            .where(KnowledgeDocument.knowledge_category_id == category_id)
        )
        return int(await self.session.scalar(stmt) or 0)

    async def list_with_counts(
        self, *, search: str | None = None, offset: int = 0, limit: int = 50
    ) -> tuple[list[tuple[KnowledgeCategory, int]], int]:
        where_clauses = []
        if search:
            where_clauses.append(KnowledgeCategory.title.ilike(f"%{search.strip()}%"))

        total_stmt = select(func.count()).select_from(KnowledgeCategory).where(*where_clauses)
        total = int(await self.session.scalar(total_stmt) or 0)

        doc_count_col = func.count(KnowledgeDocument.doc_id).label("document_count")
        stmt = (
            select(KnowledgeCategory, doc_count_col)
            .outerjoin(
                KnowledgeDocument,
                KnowledgeDocument.knowledge_category_id == KnowledgeCategory.knowledge_category_id,
            )
            .where(*where_clauses)
            .group_by(KnowledgeCategory.knowledge_category_id)
            .order_by(KnowledgeCategory.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        rows = (await self.session.execute(stmt)).all()
        return [(row[0], int(row[1] or 0)) for row in rows], total


@dataclass(slots=True)
class KnowledgeDocumentRow:
    document: KnowledgeDocument
    category_title: str
    latest_version: KnowledgeDocumentVersion | None
    latest_content: DocumentContent | None
    version_count: int


class KnowledgeDocumentRepository(BaseRepository[KnowledgeDocument]):
    model = KnowledgeDocument

    async def get_for_update(self, doc_id: uuid.UUID) -> KnowledgeDocument:
        """Khóa dòng tài liệu (SELECT ... FOR UPDATE) để tuần tự hóa việc đánh số phiên bản mới."""
        doc = await self.session.scalar(
            select(KnowledgeDocument).where(KnowledgeDocument.doc_id == doc_id).with_for_update()
        )
        if doc is None:
            raise NotFoundError("Tài liệu tri thức không tồn tại", details={"doc_id": str(doc_id)})
        return doc

    async def list_documents(
        self,
        *,
        category_id: uuid.UUID | None = None,
        status: DocumentProcessingStatus | None = None,
        search: str | None = None,
        active_only: bool = False,
        as_of: date | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[KnowledgeDocumentRow], int]:
        ver_stats = (
            select(
                KnowledgeDocumentVersion.knowledge_document_id.label("doc_id"),
                func.max(KnowledgeDocumentVersion.version_number).label("max_ver"),
                func.count(KnowledgeDocumentVersion.version_id).label("ver_count"),
            )
            .group_by(KnowledgeDocumentVersion.knowledge_document_id)
            .subquery()
        )

        stmt = (
            select(
                KnowledgeDocument,
                KnowledgeCategory.title.label("category_title"),
                KnowledgeDocumentVersion,
                DocumentContent,
                func.coalesce(ver_stats.c.ver_count, 0).label("version_count"),
            )
            .join(
                KnowledgeCategory,
                KnowledgeCategory.knowledge_category_id == KnowledgeDocument.knowledge_category_id,
            )
            .outerjoin(ver_stats, ver_stats.c.doc_id == KnowledgeDocument.doc_id)
            .outerjoin(
                KnowledgeDocumentVersion,
                and_(
                    KnowledgeDocumentVersion.knowledge_document_id == KnowledgeDocument.doc_id,
                    KnowledgeDocumentVersion.version_number == ver_stats.c.max_ver,
                ),
            )
            .outerjoin(
                DocumentContent,
                DocumentContent.content_id == KnowledgeDocumentVersion.content_id,
            )
        )

        filters = []
        if category_id is not None:
            filters.append(KnowledgeDocument.knowledge_category_id == category_id)
        if status is not None:
            filters.append(DocumentContent.status == status)
        if search:
            filters.append(KnowledgeDocumentVersion.title.ilike(f"%{search.strip()}%"))
        if active_only:
            ref_date = as_of or date.today()
            filters.append(
                and_(
                    KnowledgeDocumentVersion.version_id.is_not(None),
                    or_(
                        KnowledgeDocumentVersion.effective_date.is_(None),
                        KnowledgeDocumentVersion.effective_date <= ref_date,
                    ),
                    or_(
                        KnowledgeDocumentVersion.expiry_date.is_(None),
                        KnowledgeDocumentVersion.expiry_date >= ref_date,
                    ),
                )
            )

        if filters:
            stmt = stmt.where(*filters)

        total_stmt = select(func.count()).select_from(stmt.subquery())
        total = int(await self.session.scalar(total_stmt) or 0)

        rows = (
            await self.session.execute(
                stmt.order_by(KnowledgeDocumentVersion.updated_at.desc().nulls_last(), KnowledgeDocument.doc_id)
                .offset(offset)
                .limit(limit)
            )
        ).all()
        items = [
            KnowledgeDocumentRow(
                document=r[0],
                category_title=r[1],
                latest_version=r[2],
                latest_content=r[3],
                version_count=int(r[4] or 0),
            )
            for r in rows
        ]
        return items, total

    async def get_detail(
        self, doc_id: uuid.UUID
    ) -> tuple[KnowledgeDocument, KnowledgeCategory, list[tuple[KnowledgeDocumentVersion, DocumentContent]]] | None:
        doc_row = (
            await self.session.execute(
                select(KnowledgeDocument, KnowledgeCategory)
                .join(
                    KnowledgeCategory,
                    KnowledgeCategory.knowledge_category_id == KnowledgeDocument.knowledge_category_id,
                )
                .where(KnowledgeDocument.doc_id == doc_id)
            )
        ).first()
        if doc_row is None:
            return None

        ver_rows = (
            await self.session.execute(
                select(KnowledgeDocumentVersion, DocumentContent)
                .join(DocumentContent, DocumentContent.content_id == KnowledgeDocumentVersion.content_id)
                .where(KnowledgeDocumentVersion.knowledge_document_id == doc_id)
                .order_by(KnowledgeDocumentVersion.version_number.desc())
            )
        ).all()
        return doc_row[0], doc_row[1], [(r[0], r[1]) for r in ver_rows]


class KnowledgeDocumentVersionRepository(BaseRepository[KnowledgeDocumentVersion]):
    model = KnowledgeDocumentVersion

    async def latest(self, knowledge_document_id: uuid.UUID) -> KnowledgeDocumentVersion | None:
        return await self.session.scalar(
            select(KnowledgeDocumentVersion)
            .where(KnowledgeDocumentVersion.knowledge_document_id == knowledge_document_id)
            .order_by(KnowledgeDocumentVersion.version_number.desc())
            .limit(1)
        )

    async def next_version_number(self, knowledge_document_id: uuid.UUID) -> int:
        max_ver = await self.session.scalar(
            select(func.max(KnowledgeDocumentVersion.version_number)).where(
                KnowledgeDocumentVersion.knowledge_document_id == knowledge_document_id
            )
        )
        return int(max_ver or 0) + 1

    async def count_by_doc(self, knowledge_document_id: uuid.UUID) -> int:
        stmt = (
            select(func.count())
            .select_from(KnowledgeDocumentVersion)
            .where(KnowledgeDocumentVersion.knowledge_document_id == knowledge_document_id)
        )
        return int(await self.session.scalar(stmt) or 0)

    async def get_with_content(
        self, version_id: uuid.UUID
    ) -> tuple[KnowledgeDocumentVersion, DocumentContent] | None:
        row = (
            await self.session.execute(
                select(KnowledgeDocumentVersion, DocumentContent)
                .join(DocumentContent, DocumentContent.content_id == KnowledgeDocumentVersion.content_id)
                .where(KnowledgeDocumentVersion.version_id == version_id)
            )
        ).first()
        if row is None:
            return None
        return row[0], row[1]

    async def list_active_content_ids(
        self, *, as_of: date | None = None, category_id: uuid.UUID | None = None
    ) -> list[uuid.UUID]:
        """Lấy content_id của các phiên bản mới nhất đang còn hiệu lực và đã INDEXED."""
        ref_date = as_of or date.today()
        latest_sub = (
            select(
                KnowledgeDocumentVersion.knowledge_document_id.label("doc_id"),
                func.max(KnowledgeDocumentVersion.version_number).label("max_ver"),
            )
            .group_by(KnowledgeDocumentVersion.knowledge_document_id)
            .subquery()
        )
        stmt = (
            select(KnowledgeDocumentVersion.content_id)
            .join(
                latest_sub,
                and_(
                    KnowledgeDocumentVersion.knowledge_document_id == latest_sub.c.doc_id,
                    KnowledgeDocumentVersion.version_number == latest_sub.c.max_ver,
                ),
            )
            .join(
                KnowledgeDocument,
                KnowledgeDocument.doc_id == KnowledgeDocumentVersion.knowledge_document_id,
            )
            .join(
                DocumentContent,
                DocumentContent.content_id == KnowledgeDocumentVersion.content_id,
            )
            .where(
                DocumentContent.status == DocumentProcessingStatus.INDEXED,
                or_(
                    KnowledgeDocumentVersion.effective_date.is_(None),
                    KnowledgeDocumentVersion.effective_date <= ref_date,
                ),
                or_(
                    KnowledgeDocumentVersion.expiry_date.is_(None),
                    KnowledgeDocumentVersion.expiry_date >= ref_date,
                ),
            )
        )
        if category_id is not None:
            stmt = stmt.where(KnowledgeDocument.knowledge_category_id == category_id)
        return list((await self.session.scalars(stmt)).all())

    async def get_versions_by_content_ids(
        self, content_ids: Sequence[uuid.UUID]
    ) -> dict[uuid.UUID, KnowledgeDocumentVersion]:
        if not content_ids:
            return {}
        rows = (
            await self.session.scalars(
                select(KnowledgeDocumentVersion)
                .where(KnowledgeDocumentVersion.content_id.in_(list(content_ids)))
                .order_by(KnowledgeDocumentVersion.updated_at.desc())
            )
        ).all()
        mapping: dict[uuid.UUID, KnowledgeDocumentVersion] = {}
        for ver in rows:
            mapping.setdefault(ver.content_id, ver)
        return mapping
