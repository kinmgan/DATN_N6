"""Task: OCR -> chunk -> embed (cho tài liệu tri thức và tài liệu hồ sơ). Mỏng: chỉ gọi IngestionService."""

from __future__ import annotations

import logging
from typing import Any

from app.infrastructure.database import session_scope
from app.modules.knowledge.services.ingestion_service import IngestionService
from app.workers.schemas import IngestDocumentPayload

logger = logging.getLogger(__name__)


async def ingest_document(ctx: dict[str, Any], payload: dict[str, Any] | str) -> int:
    job = (
        IngestDocumentPayload(content_id=payload)
        if isinstance(payload, str)
        else IngestDocumentPayload.model_validate(payload)
    )
    cid = job.content_id
    try:
        async with session_scope() as session:
            return await IngestionService(session).ingest(cid)
    except Exception:
        logger.exception("ingest_failed", extra={"content_id": str(cid)})
        # Transaction trên đã rollback -> đánh dấu FAILED trong session mới rồi ném lỗi để ARQ retry.
        async with session_scope() as session:
            await IngestionService(session).mark_failed(cid)
        raise
