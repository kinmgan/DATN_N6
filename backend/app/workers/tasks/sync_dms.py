"""Task: đồng bộ tài liệu hồ sơ vay từ DMS vào workspace và chuẩn bị sẵn sàng (UC-05b)."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select

from app.core.enums import WorkspaceStatus
from app.infrastructure.database import session_scope
from app.infrastructure.external import get_external_gateway
from app.modules.knowledge.services.content_service import ContentService
from app.modules.knowledge.services.ingestion_service import IngestionService
from app.modules.workspace.models import SourceDocument, Workspace
from app.workers.schemas import SyncDmsPayload

logger = logging.getLogger(__name__)


async def sync_dms(ctx: dict[str, Any], payload: dict[str, Any] | None = None) -> None:
    job = SyncDmsPayload.model_validate(payload) if payload is not None else SyncDmsPayload()
    ws_id = job.workspace_id
    app_id = job.application_id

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
                ingestion_svc = IngestionService(session)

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

                    # Nếu chưa có content_id, tải file từ DMS và lưu vật lý + lập chỉ mục
                    if not source_doc.content_id:
                        try:
                            raw_bytes, mime = await gateway.dms.download(dms_doc.document_id)
                            content, _ = await content_svc.store_file(
                                raw_bytes,
                                mime,
                                filename=f"{dms_doc.document_id}.txt",
                            )
                            source_doc.content_id = content.content_id
                            await session.flush()

                            try:
                                await ingestion_svc.ingest(content.content_id)
                            except Exception:
                                logger.warning(
                                    "ingest_dms_doc_failed",
                                    extra={"content_id": str(content.content_id)},
                                )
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

            # 3. Khi worker xử lý xong toàn bộ tác vụ chuẩn bị -> Cập nhật Workspace sang READY
            if ws and ws.status == WorkspaceStatus.CREATED:
                ws.status = WorkspaceStatus.READY
                await session.flush()
                logger.info(
                    "workspace_marked_ready_by_worker",
                    extra={"workspace_id": str(ws.workspace_id)},
                )
    except Exception as e:
        logger.warning(
            "sync_dms_session_failed",
            extra={"error": str(e), "payload": job.to_transport_dict()},
        )
