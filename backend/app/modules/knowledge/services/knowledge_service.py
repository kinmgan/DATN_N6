from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import DocumentProcessingStatus
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    UnsupportedDocumentError,
)
from app.infrastructure.document_processing import Embedder, get_embedder
from app.infrastructure.storage import StorageClient
from app.modules.knowledge.models import (
    DocumentContent,
    KnowledgeCategory,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
)
from app.modules.knowledge.repositories.knowledge_repository import (
    ChunkHit,
    DocumentChunkRepository,
    KnowledgeCategoryRepository,
    KnowledgeDocumentRepository,
    KnowledgeDocumentRow,
    KnowledgeDocumentVersionRepository,
)
from app.modules.knowledge.services.content_service import ContentService

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB

_EXT_TO_MIME: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".bmp": "image/bmp",
    ".webp": "image/webp",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".csv": "text/csv",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword",
}

_ALLOWED_IMAGE_MIMES = {
    "image/png",
    "image/jpeg",
    "image/tiff",
    "image/bmp",
    "image/webp",
}

_ALLOWED_WORD_MIMES = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
}


def _normalize_mime_type(mime_type: str | None, filename: str | None) -> str:
    mt = (mime_type or "").split(";")[0].strip().lower()
    if mt in ("", "application/octet-stream") and filename:
        ext = Path(filename).suffix.lower()
        mt = _EXT_TO_MIME.get(ext, mt)
    if mt == "application/pdf" or mt in _ALLOWED_IMAGE_MIMES or mt.startswith("text/") or mt in _ALLOWED_WORD_MIMES:
        return mt
    raise UnsupportedDocumentError(
        f"Định dạng tệp không được hỗ trợ ({mt or 'unknown'}). Chỉ hỗ trợ PDF, Word (DOCX/DOC), ảnh (PNG/JPEG/TIFF/BMP/WEBP) và văn bản (TXT/MD/CSV)."
    )


def _validate_effective_range(effective_date: date | None, expiry_date: date | None) -> None:
    if effective_date is not None and expiry_date is not None and expiry_date < effective_date:
        raise BadRequestError("Ngày hết hiệu lực phải lớn hơn hoặc bằng ngày có hiệu lực.")


class KnowledgeService:
    def __init__(
        self,
        session: AsyncSession,
        embedder: Embedder | None = None,
        storage: StorageClient | None = None,
    ):
        self.session = session
        self.categories = KnowledgeCategoryRepository(session)
        self.documents = KnowledgeDocumentRepository(session)
        self.versions = KnowledgeDocumentVersionRepository(session)
        self.chunks = DocumentChunkRepository(session)
        self.content_service = ContentService(session, storage=storage)
        self._embedder = embedder
        # (content_id, force) cần đẩy sang worker SAU khi controller commit transaction
        self._pending_ingests: list[tuple[uuid.UUID, bool]] = []

    # ── Điều phối ingest sau commit ───────────────────────────────────────────

    async def _register_ingest(self, content: DocumentContent, created: bool) -> None:
        """Ghi nhận content cần ingest.

        - Nội dung mới -> ingest bình thường (job_id cố định chống trùng).
        - Nội dung trùng hash nhưng lần xử lý trước `FAILED` -> đưa về `PENDING` và ingest lại (force).
        """
        if created:
            self._pending_ingests.append((content.content_id, False))
        elif content.status == DocumentProcessingStatus.FAILED:
            await self.content_service.contents.update(content, status=DocumentProcessingStatus.PENDING)
            self._pending_ingests.append((content.content_id, True))

    async def dispatch_pending_ingests(self) -> None:
        """Gọi SAU khi commit: đẩy các yêu cầu ingest đã ghi nhận sang ARQ worker."""
        pending, self._pending_ingests = self._pending_ingests, []
        for content_id, force in pending:
            await self.content_service.enqueue_ingest(content_id, force=force)

    async def search(
        self, query: str, *, content_ids: Sequence[uuid.UUID] | None = None, top_k: int = 8
    ) -> list[ChunkHit]:
        """Tìm kiếm ngữ nghĩa. Agent/tool dùng hàm này; truyền `content_ids` để giới hạn phạm vi
        (vd. các content của workspace, hoặc các version đang hiệu lực của kho tri thức)."""
        embedder = self._embedder or get_embedder()
        [vec] = await embedder.embed([query])
        return await self.chunks.search(vec, content_ids=content_ids, top_k=top_k)

    # ── Danh mục (Categories) ─────────────────────────────────────────────────

    async def list_categories(
        self, *, search: str | None = None, offset: int = 0, limit: int = 50
    ) -> tuple[list[tuple[KnowledgeCategory, int]], int]:
        return await self.categories.list_with_counts(search=search, offset=offset, limit=limit)

    async def create_category(self, title: str) -> KnowledgeCategory:
        clean_title = title.strip()
        if not clean_title:
            raise BadRequestError("Tên danh mục không được để trống.")
        existing = await self.categories.get_by_title(clean_title)
        if existing is not None:
            raise ConflictError(f"Danh mục '{clean_title}' đã tồn tại.")
        return await self.categories.create(title=clean_title)

    async def update_category(self, category_id: uuid.UUID, title: str) -> KnowledgeCategory:
        cat = await self.categories.get_or_raise(category_id)
        clean_title = title.strip()
        if not clean_title:
            raise BadRequestError("Tên danh mục không được để trống.")
        existing = await self.categories.get_by_title(clean_title)
        if existing is not None and existing.knowledge_category_id != category_id:
            raise ConflictError(f"Danh mục '{clean_title}' đã tồn tại.")
        return await self.categories.update(cat, title=clean_title)

    async def delete_category(self, category_id: uuid.UUID) -> None:
        cat = await self.categories.get_or_raise(category_id)
        doc_count = await self.categories.count_documents(category_id)
        if doc_count > 0:
            raise ConflictError(
                f"Không thể xóa danh mục đang chứa {doc_count} tài liệu. Vui lòng chuyển hoặc xóa tài liệu trước."
            )
        await self.categories.delete(cat)

    # ── Tài liệu & Phiên bản (Documents & Versions) ───────────────────────────

    async def list_documents(
        self,
        *,
        category_id: uuid.UUID | None = None,
        status: DocumentProcessingStatus | None = None,
        search: str | None = None,
        active_only: bool = False,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[KnowledgeDocumentRow], int]:
        return await self.documents.list_documents(
            category_id=category_id,
            status=status,
            search=search,
            active_only=active_only,
            offset=offset,
            limit=limit,
        )

    async def get_document_detail(
        self, doc_id: uuid.UUID
    ) -> tuple[KnowledgeDocument, KnowledgeCategory, list[tuple[KnowledgeDocumentVersion, DocumentContent]]]:
        detail = await self.documents.get_detail(doc_id)
        if detail is None:
            raise NotFoundError("Tài liệu tri thức không tồn tại", details={"doc_id": str(doc_id)})
        return detail

    async def create_document_with_upload(
        self,
        *,
        knowledge_category_id: uuid.UUID,
        title: str,
        data: bytes,
        mime_type: str | None,
        filename: str | None,
        effective_date: date | None = None,
        expiry_date: date | None = None,
        updated_by: uuid.UUID | None = None,
    ) -> tuple[KnowledgeDocument, KnowledgeDocumentVersion, DocumentContent, bool]:
        await self.categories.get_or_raise(knowledge_category_id)
        clean_title = title.strip()
        if not clean_title:
            raise BadRequestError("Tiêu đề tài liệu không được để trống.")
        _validate_effective_range(effective_date, expiry_date)

        if not data:
            raise BadRequestError("Tệp tải lên không được rỗng.")
        if len(data) > MAX_UPLOAD_BYTES:
            raise BadRequestError(f"Kích thước tệp vượt quá giới hạn {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
        resolved_mime = _normalize_mime_type(mime_type, filename)

        content, created_content = await self.content_service.store_file(
            data, resolved_mime, filename=filename
        )
        await self._register_ingest(content, created_content)
        doc = await self.documents.create(knowledge_category_id=knowledge_category_id)
        version = await self.versions.create(
            knowledge_document_id=doc.doc_id,
            content_id=content.content_id,
            version_number=1,
            title=clean_title,
            effective_date=effective_date,
            expiry_date=expiry_date,
            updated_by=updated_by,
        )
        return doc, version, content, created_content

    async def upload_new_version(
        self,
        doc_id: uuid.UUID,
        *,
        title: str,
        data: bytes,
        mime_type: str | None,
        filename: str | None,
        effective_date: date | None = None,
        expiry_date: date | None = None,
        updated_by: uuid.UUID | None = None,
    ) -> tuple[KnowledgeDocumentVersion, DocumentContent, bool]:
        await self.documents.get_or_raise(doc_id)
        clean_title = title.strip()
        if not clean_title:
            raise BadRequestError("Tiêu đề phiên bản không được để trống.")
        _validate_effective_range(effective_date, expiry_date)

        if not data:
            raise BadRequestError("Tệp tải lên không được rỗng.")
        if len(data) > MAX_UPLOAD_BYTES:
            raise BadRequestError(f"Kích thước tệp vượt quá giới hạn {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
        resolved_mime = _normalize_mime_type(mime_type, filename)

        content, created_content = await self.content_service.store_file(
            data, resolved_mime, filename=filename
        )
        await self._register_ingest(content, created_content)
        # Khóa tài liệu để 2 lần upload đồng thời không cùng lấy max(version_number) + 1
        await self.documents.get_for_update(doc_id)
        next_ver = await self.versions.next_version_number(doc_id)
        version = await self.versions.create(
            knowledge_document_id=doc_id,
            content_id=content.content_id,
            version_number=next_ver,
            title=clean_title,
            effective_date=effective_date,
            expiry_date=expiry_date,
            updated_by=updated_by,
        )
        return version, content, created_content

    async def update_document(
        self, doc_id: uuid.UUID, *, knowledge_category_id: uuid.UUID
    ) -> KnowledgeDocument:
        doc = await self.documents.get_or_raise(doc_id)
        await self.categories.get_or_raise(knowledge_category_id)
        return await self.documents.update(doc, knowledge_category_id=knowledge_category_id)

    async def update_version(
        self,
        version_id: uuid.UUID,
        *,
        title: str | None = None,
        effective_date: date | None = None,
        expiry_date: date | None = None,
        fields_set: set[str] | None = None,
        updated_by: uuid.UUID | None = None,
    ) -> tuple[KnowledgeDocumentVersion, DocumentContent]:
        pair = await self.versions.get_with_content(version_id)
        if pair is None:
            raise NotFoundError("Phiên bản tài liệu không tồn tại", details={"version_id": str(version_id)})
        ver, content = pair

        updates: dict[str, object] = {}
        if title is not None:
            clean_title = title.strip()
            if not clean_title:
                raise BadRequestError("Tiêu đề phiên bản không được để trống.")
            updates["title"] = clean_title

        fs = fields_set or set()
        new_eff = effective_date if "effective_date" in fs else ver.effective_date
        new_exp = expiry_date if "expiry_date" in fs else ver.expiry_date
        _validate_effective_range(new_eff, new_exp)

        if "effective_date" in fs:
            updates["effective_date"] = effective_date
        if "expiry_date" in fs:
            updates["expiry_date"] = expiry_date

        if updates:
            if updated_by is not None:
                updates["updated_by"] = updated_by
            ver = await self.versions.update(ver, **updates)
        return ver, content

    async def delete_document(self, doc_id: uuid.UUID) -> None:
        detail = await self.get_document_detail(doc_id)
        doc, _cat, ver_pairs = detail
        for ver, _content in ver_pairs:
            await self.versions.delete(ver)
        await self.documents.delete(doc)

    async def delete_version(self, version_id: uuid.UUID) -> None:
        ver = await self.versions.get_or_raise(version_id)
        total_vers = await self.versions.count_by_doc(ver.knowledge_document_id)
        if total_vers <= 1:
            raise ConflictError("Không thể xóa phiên bản duy nhất của tài liệu. Hãy xóa toàn bộ tài liệu.")
        await self.versions.delete(ver)

    async def prepare_retry_ingest(self, version_id: uuid.UUID) -> DocumentContent:
        pair = await self.versions.get_with_content(version_id)
        if pair is None:
            raise NotFoundError("Phiên bản tài liệu không tồn tại", details={"version_id": str(version_id)})
        _ver, content = pair
        if content.status == DocumentProcessingStatus.INDEXED:
            raise ConflictError("Tài liệu đã được lập chỉ mục thành công.")
        content = await self.content_service.contents.update(
            content, status=DocumentProcessingStatus.PENDING
        )
        self._pending_ingests.append((content.content_id, True))
        return content

    # ── Tìm kiếm Kho tri thức ─────────────────────────────────────────────────

    async def search_knowledge(
        self,
        query: str,
        *,
        category_id: uuid.UUID | None = None,
        active_only: bool = True,
        top_k: int = 8,
    ) -> list[tuple[ChunkHit, KnowledgeDocumentVersion | None]]:
        clean_q = query.strip()
        if not clean_q:
            return []
        if active_only:
            content_ids = await self.versions.list_active_content_ids(category_id=category_id)
            if not content_ids:
                return []
        else:
            content_ids = None

        hits = await self.search(clean_q, content_ids=content_ids, top_k=top_k)
        ver_map = await self.versions.get_versions_by_content_ids([h.chunk.content_id for h in hits])
        return [(h, ver_map.get(h.chunk.content_id)) for h in hits]
