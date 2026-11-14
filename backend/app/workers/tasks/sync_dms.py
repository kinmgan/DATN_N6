"""Task: đồng bộ tài liệu hồ sơ vay từ DMS vào workspace và chuẩn bị sẵn sàng (UC-05b).

Luồng bất đồng bộ:
1. Tải tệp từ DMS -> lưu vật lý + `document_contents` (dedupe SHA-256) -> liên kết `source_documents`.
2. COMMIT, rồi enqueue mỗi tài liệu chưa INDEXED thành 1 job `ingest_document` riêng (OCR/chunk/embed
   chạy song song trên worker, lỗi 1 tệp không chặn cả hồ sơ).
3. Workspace chuyển READY khi mọi tài liệu đã xử lý xong - ngay tại đây nếu không còn gì chờ, hoặc do
   job `ingest_document` cuối cùng cập nhật (xem `_refresh_workspace_readiness`).
"""

from __future__ import annotations

import logging
import mimetypes
import re
import uuid
from typing import Any

from sqlalchemy import select

from app.core.enums import DocumentProcessingStatus, WorkspaceStatus
from app.infrastructure.database import session_scope
from app.infrastructure.external import get_external_gateway
from app.infrastructure.redis import enqueue_job_payload, publish_workspace_event
from app.modules.knowledge.models import DocumentContent
from app.modules.knowledge.services.content_service import ContentService
from app.modules.workspace.models import SourceDocument, Workspace
from app.workers.schemas import IngestDocumentPayload, SyncDmsPayload
from app.workers.tasks.ingest_document import workspace_documents_processed

logger = logging.getLogger(__name__)

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")
_DONE = (DocumentProcessingStatus.INDEXED, DocumentProcessingStatus.FAILED)


def _storage_filename(document_id: str, mime_type: str) -> str:
    ext = mimetypes.guess_extension((mime_type or "").split(";", 1)[0].strip()) or ".bin"
    return f"{_SAFE_NAME.sub('_', document_id)}{ext}"


async def sync_dms(ctx: dict[str, Any], payload: dict[str, Any] | None = None) -> None:
    job = SyncDmsPayload.model_validate(payload) if payload is not None else SyncDmsPayload()
    ws_id = job.workspace_id
    app_id = job.application_id
    to_ingest: list[uuid.UUID] = []
    ready_event: dict[str, Any] | None = None

    try:
        async with session_scope() as session:
            ws: Workspace | None = None
            if ws_id:
                ws = await session.get(Workspace, ws_id)
                if ws and not app_id:
                    app_id = ws.credit_application_id
            elif app_id:
                ws = await session.scalar(
                    select(Workspace).where(Workspace.credit_application_id == app_id)
                )

            if app_id:
                gateway = get_external_gateway()
                try:
                    dms_docs = await gateway.dms.list_documents(app_id)
                except Exception as e:
                    logger.warning("dms_list_documents_failed", extra={"error": str(e), "app_id": str(app_id)})
                    dms_docs = []

                content_svc = ContentService(session)

                stmt = select(SourceDocument).where(SourceDocument.application_id == app_id)
                existing_docs = list((await session.scalars(stmt)).all())
                existing_urls = {d.source_url: d for d in existing_docs}

                # 1. Đồng bộ tài liệu từ DMS vào source_documents
                for dms_doc in dms_docs:
                    doc_url = f"dms://{dms_doc.document_id}"
                    source_doc = existing_urls.get(doc_url)
                    if not source_doc:
                        source_doc = SourceDocument(
                            application_id=app_id,
                            workspace_id=ws.workspace_id if ws else None,
                            doc_title=dms_doc.title,
                            document_type=dms_doc.document_type,
                            source_url=doc_url,
                        )
                        session.add(source_doc)
                        await session.flush()
                        existing_docs.append(source_doc)
                        existing_urls[doc_url] = source_doc

                    # Chưa có content -> tải từ DMS, lưu vật lý (bóc tách để worker ingest làm sau)
                    if not source_doc.content_id:
                        try:
                            raw_bytes, mime = await gateway.dms.download(dms_doc.document_id)
                            content, _ = await content_svc.store_file(
                                raw_bytes,
                                mime or dms_doc.mime_type,
                                filename=_storage_filename(dms_doc.document_id, mime or dms_doc.mime_type),
                            )
                            source_doc.content_id = content.content_id
                            await session.flush()
                        except Exception:
                            logger.warning(
                                "download_dms_doc_failed",
                                extra={"document_id": dms_doc.document_id},
                            )

                # 2. Gán workspace_id cho tất cả source_docs thuộc application
                if ws:
                    for doc in existing_docs:
                        if doc.workspace_id is None:
                            doc.workspace_id = ws.workspace_id
                await session.flush()

                # 3. Gom tài liệu cần OCR/ingest (mới tải hoặc còn dang dở). FAILED không tự enqueue lại
                #    mỗi chu kỳ cron để tránh lặp lỗi - xử lý lại bằng IngestDocumentPayload(force=True).
                content_ids = {d.content_id for d in existing_docs if d.content_id}
                if content_ids:
                    rows = await session.execute(
                        select(DocumentContent.content_id, DocumentContent.status).where(
                            DocumentContent.content_id.in_(content_ids)
                        )
                    )
                    to_ingest = [cid for cid, st in rows.all() if st not in _DONE]

            # 4. Không còn tài liệu nào chờ xử lý -> Workspace READY ngay
            if ws and ws.status == WorkspaceStatus.CREATED and not to_ingest:
                if await workspace_documents_processed(session, ws.workspace_id):
                    ws.status = WorkspaceStatus.READY
                    await session.flush()
                    ready_event = {
                        "type": "workspace_ready",
                        "workspace_id": str(ws.workspace_id),
                        "application_id": str(ws.credit_application_id) if ws.credit_application_id else None,
                        "workspace_status": WorkspaceStatus.READY.value,
                        "title": ws.title,
                    }
                    logger.info(
                        "workspace_marked_ready_by_worker",
                        extra={"workspace_id": str(ws.workspace_id)},
                    )
    except Exception as e:
        logger.warning(
            "sync_dms_session_failed",
            extra={"error": str(e), "payload": job.to_transport_dict()},
        )
        return

    if ready_event is not None:
        await publish_workspace_event(ready_event)

    # 5. Sau COMMIT mới enqueue (worker ingest phải thấy bản ghi). job_id cố định chống trùng.
    for cid in to_ingest:
        try:
            await enqueue_job_payload(IngestDocumentPayload(content_id=cid))
        except Exception as e:
            logger.warning("enqueue_ingest_failed", extra={"content_id": str(cid), "error": str(e)})
    if to_ingest:
        logger.info(
            "sync_dms_ingest_enqueued",
            extra={"count": len(to_ingest), "workspace_id": str(ws_id) if ws_id else None},
        )
