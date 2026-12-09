"""Task nền: OCR -> chuẩn hóa raw text -> chunk -> embed cho MỌI `document_contents`
(tài liệu tri thức / văn bản pháp lý và tài liệu hồ sơ doanh nghiệp). Mỏng: nghiệp vụ ở IngestionService.

Producer (API, sync_dms...) chỉ việc lưu tệp + COMMIT rồi enqueue `IngestDocumentPayload`; job_id cố định
`ingest:<content_id>` chống xử lý trùng. Lỗi tạm thời (storage, embedding API...) được retry có giãn cách;
lỗi vĩnh viễn (định dạng không hỗ trợ, file hỏng) đánh dấu FAILED ngay, không retry.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from arq.worker import Retry
from sqlalchemy import select

from app.core.enums import DocumentProcessingStatus, WorkspaceStatus
from app.core.exceptions import NotFoundError, OcrEngineUnavailableError, UnsupportedDocumentError
from app.infrastructure.database import session_scope
from app.infrastructure.document_processing import OcrCancelledError, ProgressCallback
from app.infrastructure.redis import (
    clear_document_error,
    get_redis,
    publish_workspace_event,
    set_document_error,
    set_workspace_sync_state,
)
from app.modules.appraisal.services.page_bootstrap import enqueue_appraisal_on_ready
from app.modules.knowledge.models import DocumentContent
from app.modules.knowledge.services.ingestion_service import IngestionService
from app.modules.workspace.models import SourceDocument, Workspace
from app.workers.schemas import IngestDocumentPayload

logger = logging.getLogger(__name__)

MAX_TRIES = 3  # khớp WorkerSettings.max_tries
RETRY_BACKOFF_SECONDS = 30
HEARTBEAT_TTL_SECONDS = 360
STUCK_INGEST_GRACE_SECONDS = 360
_HEARTBEAT_PREFIX = "credit:ingest_hb:"
_TERMINAL = (DocumentProcessingStatus.INDEXED, DocumentProcessingStatus.FAILED)
_IN_PROGRESS = (DocumentProcessingStatus.PENDING, DocumentProcessingStatus.TEXT_EXTRACTED)


def _format_transient_error(exc: Exception) -> str:
    msg = str(exc).strip()
    return f"{type(exc).__name__}: {msg}" if msg else type(exc).__name__


async def _set_heartbeat(cid: uuid.UUID, detail: str = "running") -> None:
    try:
        await get_redis().set(f"{_HEARTBEAT_PREFIX}{cid}", detail, ex=HEARTBEAT_TTL_SECONDS)
    except Exception:  # noqa: BLE001
        pass


async def _clear_heartbeat(cid: uuid.UUID) -> None:
    try:
        await get_redis().delete(f"{_HEARTBEAT_PREFIX}{cid}")
    except Exception:  # noqa: BLE001
        pass


async def _is_ingest_active(cid: uuid.UUID) -> bool:
    try:
        val = await get_redis().get(f"{_HEARTBEAT_PREFIX}{cid}")
        if val:
            return True
        # Kiểm tra cả key job của ARQ trong trường hợp job đang xếp hàng chờ chạy
        in_queue = await get_redis().exists(f"arq:job:ingest:{cid}", f"arq:in-progress:ingest:{cid}")
        return bool(in_queue)
    except Exception:  # noqa: BLE001
        return False


async def _build_progress_listener(cid: uuid.UUID) -> ProgressCallback | None:
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return None

    def _on_page(page_no: int, total_pages: int) -> None:
        loop.call_soon_threadsafe(
            lambda: asyncio.create_task(_set_heartbeat(cid, f"page:{page_no}/{total_pages}"))
        )

    return _on_page


async def ingest_document(ctx: dict[str, Any], payload: dict[str, Any] | str) -> int:
    job = (
        IngestDocumentPayload(content_id=payload)
        if isinstance(payload, str)
        else IngestDocumentPayload.model_validate(payload)
    )
    cid = job.content_id
    job_try = int(ctx.get("job_try", 1) or 1)
    await _set_heartbeat(cid, f"try:{job_try}")
    listener = await _build_progress_listener(cid)
    ingest_kwargs: dict[str, Any] = {"skip_if_indexed": not job.force}
    if listener is not None:
        ingest_kwargs["on_progress"] = listener

    try:
        async with session_scope() as session:
            n = await IngestionService(session).ingest(cid, **ingest_kwargs)
        await clear_document_error(cid)
        await _clear_heartbeat(cid)
        await _refresh_workspace_readiness(cid)
        return n
    except (asyncio.CancelledError, OcrCancelledError):
        logger.warning("ingest_cancelled", extra={"content_id": str(cid), "try": job_try})
        await _clear_heartbeat(cid)
        await set_document_error(cid, "Quá thời gian xử lý tài liệu. Vui lòng thử lại.")
        await _mark_failed(cid)
        await _refresh_workspace_readiness(cid)
        return 0
    except (UnsupportedDocumentError, NotFoundError) as e:
        if isinstance(e, OcrEngineUnavailableError):
            err_detail = _format_transient_error(e)
            if job_try < MAX_TRIES:
                logger.warning(
                    "ingest_failed_retrying", extra={"content_id": str(cid), "try": job_try, "error": err_detail}
                )
                await set_document_error(
                    cid, f"Tài liệu đang được tự động thử lại (lần {job_try}/{MAX_TRIES}): {err_detail}"
                )
                raise Retry(defer=RETRY_BACKOFF_SECONDS * job_try) from e
            await _clear_heartbeat(cid)
            await set_document_error(
                cid, f"Hệ thống nhận diện văn bản đang bận hoặc không phản hồi ({err_detail}). Vui lòng thử lại sau."
            )
            await _mark_failed(cid)
            await _refresh_workspace_readiness(cid)
            raise
        logger.warning("ingest_failed_permanent", extra={"content_id": str(cid), "error": str(e)})
        await _clear_heartbeat(cid)
        await set_document_error(
            cid, str(e).strip() or "Định dạng tài liệu không được hỗ trợ hoặc tệp không hợp lệ."
        )
        await _mark_failed(cid)
        await _refresh_workspace_readiness(cid)
        return 0
    except Exception as e:
        err_detail = _format_transient_error(e)
        if job_try < MAX_TRIES:
            logger.warning(
                "ingest_failed_retrying", extra={"content_id": str(cid), "try": job_try, "error": err_detail}
            )
            await set_document_error(
                cid, f"Tài liệu đang được tự động thử lại (lần {job_try}/{MAX_TRIES}): {err_detail}"
            )
            raise Retry(defer=RETRY_BACKOFF_SECONDS * job_try) from e
        logger.exception("ingest_failed", extra={"content_id": str(cid), "try": job_try, "error": err_detail})
        await _clear_heartbeat(cid)
        await set_document_error(
            cid, f"Không thể đọc hoặc trích xuất nội dung từ tệp này ({err_detail}). Vui lòng kiểm tra tệp và thử lại."
        )
        await _mark_failed(cid)
        await _refresh_workspace_readiness(cid)
        raise


async def reap_stuck_ingests(ctx: dict[str, Any]) -> int:
    """Cron dọn dẹp các `document_contents` bị kẹt ở PENDING/TEXT_EXTRACTED khi worker tắt đột ngột."""
    cutoff = datetime.now(UTC) - timedelta(seconds=STUCK_INGEST_GRACE_SECONDS)
    stmt = select(DocumentContent.content_id).where(
        DocumentContent.status.in_(_IN_PROGRESS),
        DocumentContent.created_at < cutoff,
    )
    async with session_scope() as session:
        candidates = list((await session.scalars(stmt)).all())

    reaped = 0
    for cid in candidates:
        if await _is_ingest_active(cid):
            continue
        await set_document_error(cid, "Tiến trình xử lý bị gián đoạn. Vui lòng nhấn Thử lại.")
        await _mark_failed(cid)
        await _refresh_workspace_readiness(cid)
        reaped += 1
    if reaped:
        logger.warning("reaped_stuck_ingests", extra={"count": reaped})
    return reaped


async def _mark_failed(cid: uuid.UUID) -> None:
    # Transaction ingest đã rollback -> đánh dấu FAILED trong session mới.
    async with session_scope() as session:
        await IngestionService(session).mark_failed(cid)


async def get_workspace_document_counts(session: Any, workspace_id: uuid.UUID) -> tuple[int, int, int, int]:
    """Trả `(total, indexed, failed, pending)` của các SourceDocument thuộc workspace."""
    rows = (
        await session.execute(
            select(SourceDocument.doc_id, SourceDocument.content_id, DocumentContent.status)
            .outerjoin(DocumentContent, DocumentContent.content_id == SourceDocument.content_id)
            .where(SourceDocument.workspace_id == workspace_id)
        )
    ).all()
    total = len(rows)
    indexed = sum(1 for _, cid, st in rows if cid is not None and st == DocumentProcessingStatus.INDEXED)
    failed = sum(1 for _, cid, st in rows if cid is not None and st == DocumentProcessingStatus.FAILED)
    pending = max(0, total - indexed - failed)
    return total, indexed, failed, pending


async def _refresh_workspace_readiness(cid: uuid.UUID) -> None:
    """Cập nhật tiến độ Workspace và chuyển sang READY khi hoàn tất (hoặc báo lỗi nếu hỏng 100%).

    Chính sách Partial Failure:
    - Khi không còn tài liệu `pending`:
      + Nếu có >= 1 tài liệu `INDEXED` -> chuyển Workspace sang `READY` (kèm `has_failures` nếu có file lỗi).
      + Nếu `indexed == 0` và `failed > 0` (lỗi 100%) -> giữ Workspace ở `CREATED` và phát `workspace_failed`.
    """
    events: list[dict[str, Any]] = []
    became_ready: list[uuid.UUID] = []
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
                if ws is None or ws.status == WorkspaceStatus.CLOSED:
                    continue
                total, indexed, failed, pending = await get_workspace_document_counts(session, ws_id)
                app_id_str = str(ws.credit_application_id) if ws.credit_application_id else None
                base_payload = {
                    "workspace_id": str(ws.workspace_id),
                    "application_id": app_id_str,
                    "title": ws.title,
                    "total_documents": total,
                    "indexed_documents": indexed,
                    "failed_documents": failed,
                    "pending_documents": pending,
                }

                if pending > 0:
                    await set_workspace_sync_state(
                        ws.workspace_id,
                        {
                            **base_payload,
                            "step": f"Đang xử lý tài liệu ({indexed + failed}/{total})",
                            "error_message": None,
                        },
                    )
                    events.append(
                        {
                            "type": "workspace_progress",
                            "workspace_status": ws.status.value,
                            "step": f"Đang xử lý tài liệu ({indexed + failed}/{total})",
                            **base_payload,
                        }
                    )
                elif total > 0 and indexed > 0:
                    if ws.status == WorkspaceStatus.CREATED:
                        ws.status = WorkspaceStatus.READY
                        became_ready.append(ws.workspace_id)
                    warn_msg = (
                        f"Hoàn tất {indexed}/{total} tài liệu ({failed} tài liệu lỗi cần kiểm tra)."
                        if failed > 0
                        else None
                    )
                    await set_workspace_sync_state(
                        ws.workspace_id,
                        {
                            **base_payload,
                            "step": "Đã sẵn sàng" if failed == 0 else f"Hoàn tất {indexed}/{total} tài liệu",
                            "error_message": warn_msg,
                        },
                    )
                    events.append(
                        {
                            "type": "workspace_ready",
                            "workspace_status": WorkspaceStatus.READY.value,
                            "has_failures": failed > 0,
                            "error_message": warn_msg,
                            **base_payload,
                        }
                    )
                    logger.info(
                        "workspace_marked_ready_by_ingest",
                        extra={"workspace_id": str(ws_id), "indexed": indexed, "failed": failed},
                    )
                elif total > 0 and indexed == 0 and failed > 0:
                    err_msg = f"Không thể xử lý tài liệu ({failed}/{total} tệp gặp lỗi). Vui lòng kiểm tra và thử lại."
                    await set_workspace_sync_state(
                        ws.workspace_id,
                        {
                            **base_payload,
                            "step": "Xử lý tài liệu thất bại",
                            "error_message": err_msg,
                        },
                    )
                    events.append(
                        {
                            "type": "workspace_failed",
                            "workspace_status": ws.status.value,
                            "error_message": err_msg,
                            **base_payload,
                        }
                    )
                    logger.warning(
                        "workspace_all_documents_failed",
                        extra={"workspace_id": str(ws_id), "failed": failed},
                    )
        for event in events:
            await publish_workspace_event(event)
        # Sau COMMIT mới sinh trang thẩm định (worker phải thấy READY). enqueue_appraisal_on_ready không ném lỗi.
        for ready_ws_id in became_ready:
            await enqueue_appraisal_on_ready(ready_ws_id)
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
    return bool(rows) and all(content_id is not None and status in _TERMINAL for content_id, status in rows)
