from __future__ import annotations

import hashlib
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.redis import enqueue_job_payload
from app.infrastructure.storage import StorageClient, get_storage
from app.modules.knowledge.models import DocumentContent
from app.modules.knowledge.repositories.knowledge_repository import DocumentContentRepository
from app.workers.schemas import IngestDocumentPayload


class ContentService:
    """Lưu tệp vật lý (MinIO) + bản ghi `document_contents`, chống trùng theo SHA-256."""

    def __init__(self, session: AsyncSession, storage: StorageClient | None = None):
        self.contents = DocumentContentRepository(session)
        self.storage = storage or get_storage()

    async def store_file(
        self, data: bytes, mime_type: str, *, filename: str | None = None
    ) -> tuple[DocumentContent, bool]:
        """Trả (content, created). Tệp trùng hash -> dùng lại bản ghi cũ, không upload/xử lý lại.

        Nếu `created=True`, sau khi COMMIT hãy gọi `enqueue_ingest(content_id)` để worker xử lý."""
        digest = hashlib.sha256(data).hexdigest()
        existing = await self.contents.get_by_hash(digest)
        if existing:
            return existing, False

        content_id = uuid.uuid4()
        suffix = f"/{filename}" if filename else ""
        uri = await self.storage.put_object(f"raw/{content_id}{suffix}", data, mime_type)
        content = await self.contents.add(
            DocumentContent(
                content_id=content_id,
                content_hash=digest,
                mime_type=mime_type,
                raw_storage_uri=uri,
                file_size_bytes=len(data),
            )
        )
        return content, True

    async def enqueue_ingest(self, content_id: uuid.UUID, *, force: bool = False) -> None:
        """Gọi SAU khi đã commit (worker cần thấy bản ghi). job_id cố định chống enqueue trùng."""
        await enqueue_job_payload(IngestDocumentPayload(content_id=content_id, force=force))
