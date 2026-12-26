from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Any

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import DocumentProcessingStatus
from app.infrastructure.document_processing import (
    Embedder,
    OcrEngine,
    ProgressCallback,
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


def ocr_text_key(content_id: uuid.UUID, version: int) -> str:
    """Bản text thuần của lần xử lý `version` (lưu ở `document_contents.text_ocr_uri`)."""
    return f"ocr/{content_id}/v{version}.txt"


def ocr_manifest_key(content_id: uuid.UUID, version: int) -> str:
    """Mục lục JSON của lần xử lý `version`: mọi thứ trong `OcrResult.to_raw_document` trừ `blocks` của trang.

    Mỗi lần chạy một thư mục riêng, không ghi đè: chunk của lần trước (có thể đang được trích dẫn) vẫn khớp JSON.
    """
    return f"ocr/{content_id}/v{version}/manifest.json"


def ocr_page_key(content_id: uuid.UUID, version: int, page: int) -> str:
    """Một trang đầy đủ kèm khối, bảng và tọa độ của lần xử lý `version`."""
    return f"ocr/{content_id}/v{version}/pages/{page}.json"


def ocr_raw_key(content_id: uuid.UUID, version: int) -> str:
    """Tên file JSON một-file-mỗi-lần-chạy (trước khi tách theo trang). Chỉ còn dùng để đọc."""
    return f"ocr/{content_id}/v{version}.json"


def legacy_ocr_raw_key(content_id: uuid.UUID) -> str:
    """Tên file JSON trước migration 0007 (một file cho mọi lần chạy)."""
    return f"ocr/{content_id}.json"


_JSON_CONTENT_TYPE = "application/json; charset=utf-8"


def _to_json_bytes(doc: dict[str, Any]) -> bytes:
    return json.dumps(doc, ensure_ascii=False).encode("utf-8")


def _to_manifest(raw_doc: dict[str, Any]) -> dict[str, Any]:
    pages = [{k: v for k, v in page.items() if k != "blocks"} for page in raw_doc["pages"]]
    return {**raw_doc, "pages": pages}


async def write_ocr_pages(
    storage: StorageClient, content_id: uuid.UUID, version: int, raw_doc: dict[str, Any]
) -> None:
    """Ghi từng trang rồi mới ghi manifest: có manifest nghĩa là đã ghi đủ trang."""
    for page in raw_doc["pages"]:
        await storage.put_object(
            ocr_page_key(content_id, version, page["page_number"]), _to_json_bytes(page), _JSON_CONTENT_TYPE
        )
    await storage.put_object(
        ocr_manifest_key(content_id, version), _to_json_bytes(_to_manifest(raw_doc)), _JSON_CONTENT_TYPE
    )


def build_ocr_summary(raw_doc: dict[str, Any]) -> dict[str, Any]:
    """Giá trị cột `document_contents.ocr_summary`, tính từ JSON chuẩn hóa."""
    stats = raw_doc["stats"]
    return {
        "confidence": stats["confidence"],
        "page_count": raw_doc["page_count"],
        "ocr_pages": stats["ocr_pages"],
        "rotated_pages": stats["rotated_pages"],
        "review_pages": stats["review_pages"],
    }


class IngestionService:
    """Pipeline OCR -> chuẩn hóa raw text (JSON + tọa độ) -> chunk -> embed -> lưu `document_chunks`.

    Dùng chung cho tài liệu tri thức (văn bản pháp lý) và tài liệu hồ sơ doanh nghiệp vì cả hai cùng
    trỏ tới `document_contents`. Chạy lại an toàn: mỗi lần xử lý là một phiên bản (`processing_version`) mới,
    chunk cũ được đánh dấu `superseded_at` chứ không bị xóa.
    """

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
        self._ocr = ocr
        self._embedder = embedder

    @property
    def embedder(self) -> Embedder:
        if self._embedder is None:  # tạo lười: chỉ đọc JSON OCR thì không cần embedder
            self._embedder = get_embedder()
        return self._embedder

    @property
    def ocr(self) -> OcrEngine:
        if self._ocr is None:  # tạo lười: API/worker chỉ cần engine khi thực sự ingest
            self._ocr = get_ocr_engine()
        return self._ocr

    async def ingest(
        self,
        content_id: uuid.UUID,
        *,
        skip_if_indexed: bool = False,
        on_progress: ProgressCallback | None = None,
    ) -> int:
        """Trả số chunk đã lập chỉ mục. `skip_if_indexed=True`: bỏ qua nếu tài liệu đã INDEXED."""
        s = get_settings()
        content = await self.contents.get_or_raise(content_id)
        if skip_if_indexed and content.status == DocumentProcessingStatus.INDEXED:
            n = await self.chunks.count_for_content(content_id)
            logger.info("ingest_skipped_already_indexed", extra={"content_id": str(content_id), "chunks": n})
            return n

        started = time.perf_counter()
        version = content.processing_version + 1
        data = await self.storage.get_object(content.raw_storage_uri)

        # 1. OCR / trích xuất văn bản (CPU-bound -> engine tự chạy trong thread)
        try:
            result = await self.ocr.extract(data, content.mime_type, on_progress=on_progress)
        except TypeError:
            # Tương thích với engine giả trong test không nhận tham số on_progress
            result = await self.ocr.extract(data, content.mime_type)

        # 2. Lưu raw text chuẩn hóa (JSON có tọa độ + bảng) và bản text thuần
        raw_doc = result.to_raw_document()
        raw_doc["content_id"] = str(content_id)
        raw_doc["mime_type"] = content.mime_type
        raw_doc["processing_version"] = version
        await write_ocr_pages(self.storage, content_id, version, raw_doc)
        text_uri = await self.storage.put_object(
            ocr_text_key(content_id, version), result.full_text.encode("utf-8"), "text/plain; charset=utf-8"
        )
        content.page_count = result.page_count
        content.ocr_summary = build_ocr_summary(raw_doc)
        content.text_ocr_uri = text_uri
        content.status = DocumentProcessingStatus.TEXT_EXTRACTED
        await self.session.flush()

        # 3. Chunk + embed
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
                processing_version=version,
            )
            for p, v in zip(pieces, vectors, strict=True)
        ]
        await self.chunks.supersede_and_insert(content_id, rows)
        content.processing_version = version
        content.status = DocumentProcessingStatus.INDEXED
        await self.session.flush()
        logger.info(
            "ingest_done",
            extra={
                "content_id": str(content_id),
                "processing_version": version,
                "engine": result.engine,
                "pages": result.page_count,
                "chunks": len(rows),
                **raw_doc["stats"],
                "elapsed_ms": int((time.perf_counter() - started) * 1000),
            },
        )
        return len(rows)

    async def load_ocr_manifest(self, content_id: uuid.UUID, version: int | None = None) -> dict[str, Any] | None:
        """Mục lục kết quả OCR (không kèm khối). None nếu chưa trích xuất.

        `version=None`: bản của lần xử lý hiện hành.
        """
        version = await self._resolve_version(content_id, version)
        if version > 0:
            manifest = await self._read_json(ocr_manifest_key(content_id, version))
            if manifest is not None:
                return manifest
        raw_doc = await self._read_single_file(content_id, version)
        return _to_manifest(raw_doc) if raw_doc is not None else None

    async def load_ocr_page(
        self, content_id: uuid.UUID, page: int, version: int | None = None
    ) -> dict[str, Any] | None:
        """Một trang kết quả OCR kèm khối. None nếu chưa trích xuất hoặc không có trang đó."""
        _, page_data = await self.load_ocr_manifest_and_page(content_id, page, version)
        return page_data

    async def load_ocr_manifest_and_page(
        self, content_id: uuid.UUID, page: int, version: int | None = None
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        """Đọc mục lục và 1 trang OCR trong 1 lượt duy nhất (tránh đọc trùng manifest/raw JSON)."""
        version = await self._resolve_version(content_id, version)
        if version > 0:
            manifest = await self._read_json(ocr_manifest_key(content_id, version))
            if manifest is not None:
                if not 1 <= page <= manifest["page_count"]:
                    return manifest, None
                page_data = await self._read_json(ocr_page_key(content_id, version, page))
                return manifest, page_data
        raw_doc = await self._read_single_file(content_id, version)
        if raw_doc is None:
            return None, None
        manifest = _to_manifest(raw_doc)
        page_data = next((p for p in raw_doc["pages"] if p["page_number"] == page), None)
        return manifest, page_data

    async def _resolve_version(self, content_id: uuid.UUID, version: int | None) -> int:
        if version is not None:
            return version
        return (await self.contents.get_or_raise(content_id)).processing_version

    async def _read_single_file(self, content_id: uuid.UUID, version: int) -> dict[str, Any] | None:
        """Dữ liệu ghi trước khi tách theo trang; bản trước migration 0007 nằm ở tên file không có version."""
        keys = [ocr_raw_key(content_id, version)] if version > 0 else []
        if version <= 1:
            keys.append(legacy_ocr_raw_key(content_id))
        for key in keys:
            raw_doc = await self._read_json(key)
            if raw_doc is not None:
                return raw_doc
        return None

    async def _read_json(self, key: str) -> dict[str, Any] | None:
        if not await self.storage.exists(key):
            return None
        return json.loads((await self.storage.get_object(key)).decode("utf-8"))

    async def mark_failed(self, content_id: uuid.UUID) -> None:
        """Gọi trong session MỚI sau khi ingest lỗi (transaction cũ đã rollback)."""
        await self.session.execute(
            update(DocumentContent)
            .where(DocumentContent.content_id == content_id)
            .values(status=DocumentProcessingStatus.FAILED)
        )
