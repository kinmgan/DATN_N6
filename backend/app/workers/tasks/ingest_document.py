"""Task nền: OCR -> chuẩn hóa raw text -> chunk -> embed cho MỌI `document_contents`
(tài liệu tri thức / văn bản pháp lý và tài liệu hồ sơ doanh nghiệp). Mỏng: nghiệp vụ ở IngestionService.

Producer (API, sync_dms...) chỉ việc lưu tệp + COMMIT rồi enqueue `IngestDocumentPayload`; job_id cố định
`ingest:<content_id>` chống xử lý trùng. Lỗi tạm thời (storage, embedding API...) được retry có giãn cách;
lỗi vĩnh viễn (định dạng không hỗ trợ, file hỏng) đánh dấu FAILED ngay, không retry.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from arq.worker import Retry
from sqlalchemy import select

from app.core.enums import DocumentProcessingStatus, WorkspaceStatus
from app.core.exceptions import NotFoundError, UnsupportedDocumentError
from app.infrastructure.database import session_scope
from app.infrastructure.redis import publish_workspace_event
from app.modules.knowledge.models import DocumentContent
from app.modules.knowledge.services.ingestion_service import IngestionService
from app.modules.workspace.models import SourceDocument, Workspace
from app.workers.schemas import IngestDocumentPayload

logger = logging.getLogger(__name__)

MAX_TRIES = 3  # khớp WorkerSettings.max_tries
RETRY_BACKOFF_SECONDS = 30
_TERMINAL = (DocumentProcessingStatus.INDEXED, DocumentProcessingStatus.FAILED)


async def ingest_document(ctx: dict[str, Any], payload: dict[str, Any] | str) -> int:
    job = (
        IngestDocumentPayload(content_id=payload)
        if isinstance(payload, str)
        else IngestDocumentPayload.model_validate(payload)
    )
    cid = job.content_id
    job_try = int(ctx.get("job_try", 1) or 1)
    try:
        async with session_scope() as session:
            n = await IngestionService(session).ingest(cid, skip_if_indexed=not job.force)
        await _refresh_workspace_readiness(cid)
        return n
    except (UnsupportedDocumentError, NotFoundError) as e:
        logger.warning("ingest_failed_permanent", extra={"content_id": str(cid), "error": str(e)})
        await _mark_failed(cid)
        await _refresh_workspace_readiness(cid)
        return 0
    except Exception as e:
        if job_try < MAX_TRIES:
            logger.warning(
                "ingest_failed_retrying", extra={"content_id": str(cid), "try": job_try, "error": str(e)}
            )
            raise Retry(defer=RETRY_BACKOFF_SECONDS * job_try) from e
        logger.exception("ingest_failed", extra={"content_id": str(cid), "try": job_try})
        await _mark_failed(cid)
        await _refresh_workspace_readiness(cid)
        raise


async def _mark_failed(cid: uuid.UUID) -> None:
    # Transaction ingest đã rollback -> đánh dấu FAILED trong session mới.
    async with session_scope() as session:
        await IngestionService(session).mark_failed(cid)


async def _refresh_workspace_readiness(cid: uuid.UUID) -> None:
    """Workspace (CREATED) chuyển READY khi mọi tài liệu hồ sơ của nó đã xử lý xong (INDEXED/FAILED).

    Tài liệu tri thức không gắn workspace -> không có gì để làm. Lỗi ở bước này không làm hỏng job ingest.
    """
    ready_events: list[dict[str, Any]] = []
    try:
        async with session_scope() as session:
            ws_ids = (
                await session.scalars(
                    select(SourceDocument.workspace_id)
                    .where(SourceDocument.content_id == cid, SourceDocument.workspace_id.is_not(None))
                    .distinct()
                )
            ).all()
            for ws_id in ws_ids:
                ws = await session.get(Workspace, ws_id)
                if ws is None or ws.status != WorkspaceStatus.CREATED:
                    continue
                if await workspace_documents_processed(session, ws_id):
                    ws.status = WorkspaceStatus.READY
                    ready_events.append(
                        {
                            "type": "workspace_ready",
                            "workspace_id": str(ws.workspace_id),
                            "application_id": str(ws.credit_application_id)
                            if ws.credit_application_id
                            else None,
                            "workspace_status": WorkspaceStatus.READY.value,
                            "title": ws.title,
                        }
                    )
                    logger.info("workspace_marked_ready_by_ingest", extra={"workspace_id": str(ws_id)})
        for event in ready_events:
            await publish_workspace_event(event)
    except Exception:  # noqa: BLE001
        logger.exception("workspace_readiness_refresh_failed", extra={"content_id": str(cid)})


async def workspace_documents_processed(session: Any, workspace_id: uuid.UUID) -> bool:
    """True nếu mọi SourceDocument của workspace đã có nội dung ở trạng thái kết thúc (INDEXED/FAILED)."""
    rows = (
        await session.execute(
            select(SourceDocument.content_id, DocumentContent.status)
            .outerjoin(DocumentContent, DocumentContent.content_id == SourceDocument.content_id)
            .where(SourceDocument.workspace_id == workspace_id)
        )
    ).all()
    return all(content_id is not None and status in _TERMINAL for content_id, status in rows)
