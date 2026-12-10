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
from pathlib import PurePosixPath
from typing import Any

from sqlalchemy import select, update

from app.core.config import get_settings
from app.core.enums import DocumentProcessingStatus, UserRole, WorkspaceStatus
from app.infrastructure.database import session_scope
from app.infrastructure.external import get_external_gateway
from app.infrastructure.external.dms.client import make_r2_uri, resolve_r2_location
from app.infrastructure.redis import (
    clear_document_error,
    enqueue_job_payload,
    publish_workspace_event,
    set_document_error,
    set_workspace_sync_state,
    touch_ingest_heartbeat,
)
from app.modules.appraisal.services.page_bootstrap import enqueue_appraisal_on_ready
from app.modules.external_query.services.external_query_service import ExternalQueryService
from app.modules.identity.models import User
from app.modules.knowledge.models import DocumentContent
from app.modules.knowledge.services.content_service import ContentService
from app.modules.workspace.models import SourceDocument, Workspace, WorkspaceAssignment
from app.workers.schemas import IngestDocumentPayload, SyncDmsPayload
from app.workers.tasks.ingest_document import workspace_documents_processed

logger = logging.getLogger(__name__)

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")
_DONE = (DocumentProcessingStatus.INDEXED, DocumentProcessingStatus.FAILED)


def _normalize_doc_key(uri_or_key: str, default_bucket: str) -> str:
    """Chuẩn hóa URI/URL/key về object key thống nhất để so khớp chống tạo trùng SourceDocument."""
    _, key = resolve_r2_location(uri_or_key, default_bucket)
    return key


def _canonical_source_url(uri_or_key: str, default_bucket: str, *, is_real_dms: bool) -> str:
    """Sinh source_url chuẩn (`r2://<bucket>/<key>` khi dùng R2 thật, `dms://<key>` khi dùng mock)."""
    bucket, key = resolve_r2_location(uri_or_key, default_bucket)
    if is_real_dms:
        return make_r2_uri(bucket, key)
    return f"dms://{key}"


def _storage_filename(document_id: str, mime_type: str) -> str:
    try:
        _, key = resolve_r2_location(document_id, "dms")
        raw_name = PurePosixPath(key).name or document_id
    except ValueError:
        raw_name = document_id
    safe_base = _SAFE_NAME.sub("_", raw_name).strip("._") or "document"
    if PurePosixPath(safe_base).suffix:
        return safe_base
    ext = mimetypes.guess_extension((mime_type or "").split(";", 1)[0].strip()) or ".bin"
    return f"{safe_base}{ext}"


async def _resolve_prefetch_actor_id(
    session: Any, ws: Workspace, triggered_by: uuid.UUID | None
) -> uuid.UUID | None:
    """Chọn `user_id` ghi vào `external_query_records` khi Worker pre-fetch CIC/T24 (ràng buộc
    `ck_eqr_actor_exactly_one` buộc phải có user_id hoặc run_id; Worker không có run_id).

    Thứ tự: `triggered_by` (nếu user còn tồn tại) -> `admin_id` của phân công mới nhất của workspace
    -> ADMIN đang hoạt động đầu tiên. Không tìm được ai -> None (bỏ qua pre-fetch, không ném lỗi).
    """
    if triggered_by is not None and await session.get(User, triggered_by) is not None:
        return triggered_by

    assignment_admin = await session.scalar(
        select(WorkspaceAssignment.admin_id)
        .where(WorkspaceAssignment.workspace_id == ws.workspace_id)
        .order_by(WorkspaceAssignment.assigned_at.desc())
        .limit(1)
    )
    if assignment_admin is not None:
        return assignment_admin

    return await session.scalar(
        select(User.user_id)
        .where(User.role == UserRole.ADMIN, User.is_active.is_(True))
        .order_by(User.created_at.asc())
        .limit(1)
    )


async def _prefetch_external_sources(
    session: Any, ws: Workspace, job: SyncDmsPayload, gateway: Any
) -> None:
    """Best-effort: kéo sẵn snapshot CIC/T24. Mọi lỗi chỉ ghi log; không bao giờ làm gãy sync_dms hay
    ảnh hưởng điều kiện READY (idempotent nhờ `prefetch_workspace_external_sources` bỏ qua nếu đã có)."""
    try:
        actor_id = await _resolve_prefetch_actor_id(session, ws, job.triggered_by)
        if actor_id is None:
            logger.info("external_prefetch_skipped_no_actor", extra={"workspace_id": str(ws.workspace_id)})
            return
        # Savepoint: lỗi DB trong pre-fetch chỉ rollback phần pre-fetch, không làm hỏng transaction chính.
        async with session.begin_nested():
            result = await ExternalQueryService(session, gateway=gateway).prefetch_workspace_external_sources(
                workspace_id=ws.workspace_id, actor_user_id=actor_id
            )
        await session.flush()
        logger.info(
            "external_prefetch_done", extra={"workspace_id": str(ws.workspace_id), "result": result}
        )
    except Exception as e:
        logger.warning(
            "external_prefetch_failed", extra={"workspace_id": str(ws.workspace_id), "error": str(e)}
        )


async def sync_dms(ctx: dict[str, Any], payload: dict[str, Any] | None = None) -> None:
    job = SyncDmsPayload.model_validate(payload) if payload is not None else SyncDmsPayload()
    ws_id = job.workspace_id
    app_id = job.application_id
    to_ingest: list[uuid.UUID] = []
    events_to_publish: list[dict[str, Any]] = []
    became_ready: list[uuid.UUID] = []
    s = get_settings()
    default_bucket = s.dms_r2_bucket
    is_real_dms = s.mode_for("dms") == "real"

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
                if ws:
                    ws_id = ws.workspace_id

            if ws and ws.status == WorkspaceStatus.CREATED:
                await set_workspace_sync_state(
                    ws.workspace_id,
                    {
                        "workspace_id": str(ws.workspace_id),
                        "application_id": str(app_id) if app_id else None,
                        "step": "Đang kiểm tra danh mục tài liệu...",
                        "error_message": None,
                    },
                )
                await publish_workspace_event(
                    {
                        "type": "workspace_progress",
                        "workspace_id": str(ws.workspace_id),
                        "application_id": str(app_id) if app_id else None,
                        "workspace_status": ws.status.value,
                        "step": "Đang đồng bộ danh mục tài liệu...",
                    }
                )

            dms_list_error: str | None = None
            download_failures = 0
            gateway = get_external_gateway() if app_id else None

            # Pre-fetch CIC/T24 (best-effort, non-blocking): không ảnh hưởng đồng bộ DMS hay trạng thái READY.
            if ws and ws.status != WorkspaceStatus.CLOSED and app_id:
                if ws.status == WorkspaceStatus.CREATED:
                    try:
                        await publish_workspace_event(
                            {
                                "type": "workspace_progress",
                                "workspace_id": str(ws.workspace_id),
                                "application_id": str(app_id),
                                "workspace_status": ws.status.value,
                                "step": "Đang đồng bộ dữ liệu tín dụng CIC & Core Banking T24...",
                            }
                        )
                    except Exception as e:
                        logger.warning("external_prefetch_event_failed", extra={"error": str(e)})
                await _prefetch_external_sources(session, ws, job, gateway)

            if app_id:
                try:
                    dms_docs = await gateway.dms.list_documents(app_id)
                except Exception as e:
                    dms_list_error = str(e)
                    logger.warning("dms_list_documents_failed", extra={"error": str(e), "app_id": str(app_id)})
                    dms_docs = []

                content_svc = ContentService(session)

                stmt = select(SourceDocument).where(SourceDocument.application_id == app_id)
                existing_docs = list((await session.scalars(stmt)).all())
                existing_by_key: dict[str, SourceDocument] = {}
                for d in existing_docs:
                    try:
                        existing_by_key[_normalize_doc_key(d.source_url, default_bucket)] = d
                    except ValueError:
                        existing_by_key[d.source_url] = d

                # 1. Đồng bộ tài liệu từ DMS vào source_documents
                for dms_doc in dms_docs:
                    norm_key = _normalize_doc_key(dms_doc.document_id, default_bucket)
                    doc_url = _canonical_source_url(
                        dms_doc.document_id, default_bucket, is_real_dms=is_real_dms
                    )
                    source_doc = existing_by_key.get(norm_key)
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
                        existing_by_key[norm_key] = source_doc

                # 2. Tải nội dung vật lý cho mọi source_doc chưa có content_id
                dms_mime_map = {
                    _normalize_doc_key(d.document_id, default_bucket): d.mime_type for d in dms_docs
                }
                for idx_doc, source_doc in enumerate(existing_docs, start=1):
                    if ws and ws.workspace_id and source_doc.workspace_id is None:
                        source_doc.workspace_id = ws.workspace_id
                    if not source_doc.content_id:
                        try:
                            norm_key = _normalize_doc_key(source_doc.source_url, default_bucket)
                        except ValueError:
                            norm_key = source_doc.source_url
                        fallback_mime = dms_mime_map.get(norm_key) or "application/pdf"
                        try:
                            if ws:
                                await publish_workspace_event(
                                    {
                                        "type": "workspace_progress",
                                        "workspace_id": str(ws.workspace_id),
                                        "application_id": str(app_id),
                                        "workspace_status": ws.status.value,
                                        "step": f"Đang tải tệp ({idx_doc}/{len(existing_docs)}): {source_doc.doc_title}",
                                        "total_documents": len(existing_docs),
                                    }
                                )
                            dl_target = norm_key if not is_real_dms else source_doc.source_url
                            raw_bytes, mime = await gateway.dms.download(dl_target)
                            effective_mime = mime or fallback_mime
                            content, _ = await content_svc.store_file(
                                raw_bytes,
                                effective_mime,
                                filename=_storage_filename(source_doc.source_url, effective_mime),
                            )
                            source_doc.content_id = content.content_id
                            await session.flush()
                            await clear_document_error(source_doc.doc_id)
                        except Exception as dl_err:
                            download_failures += 1
                            await set_document_error(
                                source_doc.doc_id,
                                "Không thể tải tệp tài liệu từ hệ thống lưu trữ. Vui lòng thử lại.",
                            )
                            logger.warning(
                                "download_dms_doc_failed",
                                extra={"source_url": source_doc.source_url, "error": str(dl_err)},
                            )

                await session.flush()

                # 3. Gom tài liệu cần OCR/ingest.
                # Khi job.force=True (Admin nhấn Retry), đẩy lại cả các tài liệu FAILED.
                content_ids = {d.content_id for d in existing_docs if d.content_id}
                status_by_cid: dict[uuid.UUID, DocumentProcessingStatus] = {}
                if content_ids:
                    rows = await session.execute(
                        select(DocumentContent.content_id, DocumentContent.status).where(
                            DocumentContent.content_id.in_(content_ids)
                        )
                    )
                    status_by_cid = {cid: st for cid, st in rows.all()}
                    if job.force:
                        to_ingest = [
                            cid
                            for cid, st in status_by_cid.items()
                            if st != DocumentProcessingStatus.INDEXED
                        ]
                        failed_to_reset = [
                            cid for cid in to_ingest if status_by_cid.get(cid) == DocumentProcessingStatus.FAILED
                        ]
                        if failed_to_reset:
                            await session.execute(
                                update(DocumentContent)
                                .where(DocumentContent.content_id.in_(failed_to_reset))
                                .values(status=DocumentProcessingStatus.PENDING)
                            )
                            await session.flush()
                            for cid in failed_to_reset:
                                status_by_cid[cid] = DocumentProcessingStatus.PENDING
                                await touch_ingest_heartbeat(cid, "retry_queued")
                    else:
                        to_ingest = [cid for cid, st in status_by_cid.items() if st not in _DONE]

                # 4. Đánh giá tiến độ & trạng thái Workspace sau bước đồng bộ DMS
                if ws and ws.status != WorkspaceStatus.CLOSED:
                    total_docs = len(existing_docs)
                    indexed_docs = sum(
                        1
                        for d in existing_docs
                        if d.content_id and status_by_cid.get(d.content_id) == DocumentProcessingStatus.INDEXED
                    )
                    failed_content_docs = sum(
                        1
                        for d in existing_docs
                        if d.content_id
                        and status_by_cid.get(d.content_id) == DocumentProcessingStatus.FAILED
                        and d.content_id not in to_ingest
                    )
                    missing_content_docs = sum(1 for d in existing_docs if d.content_id is None)
                    failed_docs = failed_content_docs + missing_content_docs
                    pending_docs = len(to_ingest)

                    base_meta = {
                        "workspace_id": str(ws.workspace_id),
                        "application_id": str(ws.credit_application_id) if ws.credit_application_id else None,
                        "title": ws.title,
                        "total_documents": total_docs,
                        "indexed_documents": indexed_docs,
                        "failed_documents": failed_docs,
                        "pending_documents": pending_docs,
                    }

                    if to_ingest:
                        step_msg = f"Đang xử lý tài liệu ({indexed_docs}/{total_docs})"
                        await set_workspace_sync_state(
                            ws.workspace_id,
                            {**base_meta, "step": step_msg, "error_message": None},
                        )
                        events_to_publish.append(
                            {
                                "type": "workspace_progress",
                                "workspace_status": ws.status.value,
                                "step": step_msg,
                                **base_meta,
                            }
                        )
                    elif total_docs > 0 and indexed_docs > 0:
                        if ws.status == WorkspaceStatus.CREATED:
                            ws.status = WorkspaceStatus.READY
                            await session.flush()
                            became_ready.append(ws.workspace_id)
                        warn_msg = (
                            f"Hoàn tất {indexed_docs}/{total_docs} tài liệu ({failed_docs} tài liệu lỗi)."
                            if failed_docs > 0
                            else None
                        )
                        await set_workspace_sync_state(
                            ws.workspace_id,
                            {
                                **base_meta,
                                "step": "Đã sẵn sàng"
                                if failed_docs == 0
                                else f"Hoàn tất {indexed_docs}/{total_docs} tài liệu",
                                "error_message": warn_msg,
                            },
                        )
                        events_to_publish.append(
                            {
                                "type": "workspace_ready",
                                "workspace_status": WorkspaceStatus.READY.value,
                                "has_failures": failed_docs > 0,
                                "error_message": warn_msg,
                                **base_meta,
                            }
                        )
                        logger.info(
                            "workspace_marked_ready_by_worker",
                            extra={"workspace_id": str(ws.workspace_id), "indexed": indexed_docs, "failed": failed_docs},
                        )
                    elif total_docs > 0 and indexed_docs == 0 and failed_docs > 0:
                        err_msg = (
                            f"Không tải hoặc xử lý được tài liệu ({failed_docs}/{total_docs} tệp lỗi). Vui lòng thử lại."
                        )
                        await set_workspace_sync_state(
                            ws.workspace_id,
                            {**base_meta, "step": "Xử lý tài liệu thất bại", "error_message": err_msg},
                        )
                        events_to_publish.append(
                            {
                                "type": "workspace_failed",
                                "workspace_status": ws.status.value,
                                "error_message": err_msg,
                                **base_meta,
                            }
                        )
                    elif total_docs == 0 and dms_list_error:
                        err_msg = "Không thể kết nối hệ thống lưu trữ tài liệu. Vui lòng thử lại sau."
                        await set_workspace_sync_state(
                            ws.workspace_id,
                            {**base_meta, "step": "Gián đoạn kết nối", "error_message": err_msg},
                        )
                        events_to_publish.append(
                            {
                                "type": "workspace_failed",
                                "workspace_status": ws.status.value,
                                "error_message": err_msg,
                                **base_meta,
                            }
                        )
                    elif ws.status == WorkspaceStatus.CREATED and await workspace_documents_processed(
                        session, ws.workspace_id
                    ):
                        ws.status = WorkspaceStatus.READY
                        await session.flush()
                        became_ready.append(ws.workspace_id)
                        events_to_publish.append(
                            {
                                "type": "workspace_ready",
                                "workspace_status": WorkspaceStatus.READY.value,
                                "has_failures": False,
                                **base_meta,
                            }
                        )
    except Exception as e:
        logger.warning(
            "sync_dms_session_failed",
            extra={"error": str(e), "payload": job.to_transport_dict()},
        )
        if ws_id:
            err_msg = "Quá trình đồng bộ tài liệu bị gián đoạn. Vui lòng thử lại."
            await set_workspace_sync_state(
                ws_id,
                {"workspace_id": str(ws_id), "step": "Gián đoạn xử lý", "error_message": err_msg},
            )
            await publish_workspace_event(
                {
                    "type": "workspace_failed",
                    "workspace_id": str(ws_id),
                    "application_id": str(app_id) if app_id else None,
                    "error_message": err_msg,
                }
            )
        return

    for ev in events_to_publish:
        await publish_workspace_event(ev)

    # Sau COMMIT mới sinh trang thẩm định (worker phải thấy READY). enqueue_appraisal_on_ready không ném lỗi.
    for ready_ws_id in became_ready:
        await enqueue_appraisal_on_ready(ready_ws_id)

    # 5. Sau COMMIT mới enqueue (worker ingest phải thấy bản ghi).
    enqueued_count = 0
    for cid in to_ingest:
        try:
            await enqueue_job_payload(IngestDocumentPayload(content_id=cid, force=job.force))
            enqueued_count += 1
        except Exception as e:
            await set_document_error(cid, "Không thể đưa tài liệu vào tiến trình xử lý. Vui lòng thử lại.")
            logger.warning("enqueue_ingest_failed", extra={"content_id": str(cid), "error": str(e)})
    if to_ingest:
        logger.info(
            "sync_dms_ingest_enqueued",
            extra={"count": enqueued_count, "workspace_id": str(ws_id) if ws_id else None},
        )
