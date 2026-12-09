"""Fingerprint tài liệu hồ sơ: khác lúc sinh thì section bị coi là "Đã cũ"."""

from __future__ import annotations

import hashlib
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import DocumentProcessingStatus
from app.modules.knowledge.models import DocumentContent
from app.modules.workspace.models import SourceDocument


async def compute_workspace_fingerprint(session: AsyncSession, workspace_id: uuid.UUID) -> str:
    """SHA-256 trên (doc_id, content_id, status, processing_version) của tài liệu ĐÃ xử lý xong (INDEXED), theo doc_id.

    `processing_version` tăng mỗi lần xử lý lại (OCR lại) nên khối đã sinh từ văn bản cũ bị coi là stale.
    Lần xử lý đầu (version <= 1) không thêm hậu tố để fingerprint đã lưu trước migration 0007 không đổi.

    Cố ý KHÔNG tính thời điểm external query: chính lượt sinh cũng gọi truy vấn ngoài (agent) nên
    sẽ làm khối bị coi là stale ngay sau khi sinh. Tài liệu chưa xong/lỗi không được tính.
    """
    rows = (
        await session.execute(
            select(
                SourceDocument.doc_id,
                SourceDocument.content_id,
                DocumentContent.status,
                DocumentContent.processing_version,
            )
            .join(DocumentContent, DocumentContent.content_id == SourceDocument.content_id)
            .where(
                SourceDocument.workspace_id == workspace_id,
                DocumentContent.status == DocumentProcessingStatus.INDEXED,
            )
            .order_by(SourceDocument.doc_id)
        )
    ).all()
    payload = ";".join(
        f"{doc_id}|{content_id}|{getattr(status, 'value', status)}" + (f"|v{version}" if version > 1 else "")
        for doc_id, content_id, status, version in rows
    )
    return hashlib.sha256(payload.encode()).hexdigest()
