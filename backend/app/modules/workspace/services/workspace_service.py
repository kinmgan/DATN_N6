from __future__ import annotations

import asyncio
import html
import inspect
import io
import logging
import re
import threading
import uuid
from collections import OrderedDict
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import (
    ApplicationStatus,
    AssignmentStatus,
    DocumentProcessingStatus,
    UserRole,
    WorkspaceStatus,
)
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.infrastructure.document_processing import Embedder
from app.infrastructure.redis import (
    clear_document_error,
    enqueue_job_payload,
    publish_workspace_event,
    set_workspace_sync_state,
    touch_ingest_heartbeat,
)
from app.infrastructure.storage import StorageClient, get_storage
from app.modules.credit.models import CreditApplication
from app.modules.identity.models import User
from app.modules.investigation.tools.hybrid_search import (
    MAX_VECTOR_DISTANCE_THRESHOLD,
    _expand_query_for_embedding,
    keyword_fallback_search,
    merge_hybrid_hits,
    resolve_content_meta_map,
)
from app.modules.knowledge.models import (
    DocumentChunk,
    DocumentContent,
    KnowledgeCategory,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
)
from app.modules.knowledge.repositories.knowledge_repository import ChunkHit
from app.modules.knowledge.services.ingestion_service import IngestionService
from app.modules.knowledge.services.knowledge_service import KnowledgeService
from app.modules.workspace.dtos.workspace import (
    DocumentScopeLiteral,
    OcrMediaKindLiteral,
    OcrPageOut,
    WorkspaceChunkItemOut,
    WorkspaceDocumentChunksOut,
    WorkspaceDocumentItemOut,
    WorkspaceDocumentListResponse,
    WorkspaceDocumentOcrPageResponse,
    WorkspaceDocumentSearchHitOut,
    WorkspaceDocumentSearchResponse,
)
from app.modules.workspace.models import SourceDocument, Workspace, WorkspaceAssignment
from app.modules.workspace.repositories.workspace_repository import (
    SourceDocumentRepository,
    WorkspaceAssignmentRepository,
    WorkspaceRepository,
)

logger = logging.getLogger(__name__)

_DEFAULT_A4_WIDTH = 595.28
_DEFAULT_A4_HEIGHT = 841.89
_SAFE_FILENAME_RE = re.compile(r"[^0-9A-Za-z._-]+")


def _normalize_chunk_bounding_boxes(raw_boxes: Any) -> list[dict[str, Any]] | None:
    """Chuẩn hóa `DocumentChunk.bounding_boxes` (JSONB) về `list[dict[str, Any]] | None`."""
    if raw_boxes is None:
        return None
    if isinstance(raw_boxes, list):
        return [item for item in raw_boxes if isinstance(item, dict)]
    if isinstance(raw_boxes, dict):
        return [raw_boxes]
    return None


def _media_kind(mime_type: str | None) -> OcrMediaKindLiteral:
    mime = (mime_type or "").split(";", 1)[0].strip().lower()
    if mime == "application/pdf":
        return "pdf"
    return "image" if mime.startswith("image/") else "other"


def _build_safe_ascii_filename(title: str | None, content_id: uuid.UUID, mime_type: str | None) -> str:
    """Sinh tên tệp ASCII an toàn cho header `Content-Disposition`."""
    mt = (mime_type or "application/pdf").split(";", 1)[0].strip().lower()
    ext_map = {
        "application/pdf": ".pdf",
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/tiff": ".tiff",
        "image/bmp": ".bmp",
        "image/webp": ".webp",
        "text/plain": ".txt",
        "text/markdown": ".md",
        "text/csv": ".csv",
    }
    ext = ext_map.get(mt, ".pdf")
    raw_name = (title or f"document-{content_id}").strip()
    cleaned = _SAFE_FILENAME_RE.sub("_", raw_name).strip("._")
    if not cleaned:
        cleaned = f"document-{str(content_id)[:8]}"
    if not cleaned.lower().endswith(ext):
        cleaned = f"{cleaned}{ext}"
    return cleaned


_PDF_HEADER_CSS = """
body {
    margin: 0;
    padding: 0;
    font-family: sans-serif;
    font-size: 9pt;
    color: #59667a;
}
"""

_PDF_BOX_CSS = """
body {
    margin: 0;
    padding: 0;
    font-family: sans-serif;
    font-size: 9pt;
    line-height: 1.38;
    color: #1a2433;
    word-wrap: break-word;
}
p { margin: 0 0 3pt 0; }
"""

_PDF_STORY_CSS = """
body {
    margin: 0;
    padding: 0;
    font-family: sans-serif;
    font-size: 9.5pt;
    line-height: 1.48;
    color: #1a2433;
}
h1, h2, h3, h4 {
    color: #0f172a;
    margin: 10pt 0 4pt 0;
    line-height: 1.3;
}
h1 { font-size: 13pt; }
h2 { font-size: 11.5pt; }
h3 { font-size: 10.5pt; }
h4 { font-size: 10pt; }
p { margin: 0 0 5pt 0; }
pre {
    font-family: monospace;
    font-size: 8.5pt;
    background-color: #f8fafc;
    padding: 4pt 6pt;
    margin: 4pt 0;
    white-space: pre-wrap;
}
hr {
    border: none;
    border-top: 0.6pt solid #cbd5e1;
    margin: 8pt 0;
}
"""


def _text_to_simple_html(text: str) -> str:
    """Chuyển văn bản thuần / Markdown sang HTML an toàn (escaped) để PyMuPDF render Unicode tiếng Việt."""
    parts: list[str] = []
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        if stripped in ("---", "***", "___"):
            parts.append("<hr/>")
            continue
        heading_match = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if heading_match:
            level = len(heading_match.group(1))
            parts.append(f"<h{level}>{html.escape(heading_match.group(2))}</h{level}>")
            continue
        parts.append(f"<p>{html.escape(raw_line)}</p>")
    if not parts:
        return "<p>(Tài liệu trống)</p>"
    return "".join(parts)


def _stamp_unicode_page_header(page: Any, *, doc_title: str, pno: int, total_pages: int) -> None:
    """Vẽ header tiếng Việt Unicode ở đầu trang PDF bằng `insert_htmlbox`."""
    import pymupdf as fitz

    page_w = float(page.rect.width)
    header_rect = fitz.Rect(36, 18, page_w - 36, 44)
    header_html = f"<p>{html.escape(doc_title)} &mdash; Trang {pno}/{total_pages}</p>"
    page.insert_htmlbox(header_rect, header_html, css=_PDF_HEADER_CSS, scale_low=0.6)
    page.draw_line(
        fitz.Point(36, 48),
        fitz.Point(page_w - 36, 48),
        color=(0.82, 0.85, 0.9),
        width=0.6,
    )


def _synthesize_pdf_from_text(*, doc_title: str, text: str) -> bytes:
    """Dựng PDF nhiều trang chuẩn A4 hỗ trợ tiếng Việt Unicode từ văn bản thuần / Markdown bằng `fitz.Story`."""
    import pymupdf as fitz

    mediabox = fitz.Rect(0, 0, _DEFAULT_A4_WIDTH, _DEFAULT_A4_HEIGHT)
    body_rect = fitz.Rect(40, 58, _DEFAULT_A4_WIDTH - 40, _DEFAULT_A4_HEIGHT - 36)
    body_html = f"<html><body>{_text_to_simple_html(text)}</body></html>"

    buf = io.BytesIO()
    story = fitz.Story(body_html, user_css=_PDF_STORY_CSS)
    writer = fitz.DocumentWriter(buf)
    try:
        more = 1
        page_guard = 0
        while more and page_guard < 120:
            dev = writer.begin_page(mediabox)
            more, _ = story.place(body_rect)
            story.draw(dev)
            writer.end_page()
            page_guard += 1
    finally:
        writer.close()

    pdf_doc = fitz.open(stream=buf.getvalue(), filetype="pdf")
    try:
        if len(pdf_doc) == 0:
            pdf_doc.new_page(width=_DEFAULT_A4_WIDTH, height=_DEFAULT_A4_HEIGHT)
        total_pages = len(pdf_doc)
        for idx in range(total_pages):
            _stamp_unicode_page_header(
                pdf_doc[idx],
                doc_title=doc_title,
                pno=idx + 1,
                total_pages=total_pages,
            )
        return pdf_doc.tobytes()
    finally:
        pdf_doc.close()


def _synthesize_pdf_from_chunks(
    *,
    doc_title: str,
    chunks: Sequence[DocumentChunk],
    declared_page_count: int | None = None,
) -> bytes:
    """Dựng tài liệu PDF chuẩn A4 (`595.28 x 841.89`) từ danh sách `DocumentChunk` và `bounding_boxes`.

    Được dùng làm fallback an toàn khi `raw_storage_uri` là URI seed (`s3://seed/...`) hoặc
    tệp vật lý chưa tồn tại trên MinIO trong môi trường Dev/Test, giúp trình xem PDF gốc và
    lớp phủ Highlight tọa độ (`bounding_boxes`) luôn khớp 100% và không bao giờ lỗi 404.
    """
    import pymupdf as fitz

    max_chunk_page = max((ch.page_number or 1 for ch in chunks), default=1)
    max_box_page = 1
    has_any_boxes = False
    for ch in chunks:
        boxes = _normalize_chunk_bounding_boxes(ch.bounding_boxes) or []
        for b in boxes:
            if all(isinstance(b.get(k), (int, float)) for k in ("x0", "y0", "x1", "y1")):
                has_any_boxes = True
            p_val = b.get("page")
            if isinstance(p_val, int) and p_val > max_box_page:
                max_box_page = p_val

    total_pages = max(1, declared_page_count or 1, max_chunk_page, max_box_page)

    # Tài liệu văn bản thuần / Markdown không có tọa độ và không phân trang -> tự động phân trang Unicode
    if not has_any_boxes and total_pages == 1 and chunks:
        joined_text = "\n\n".join(
            (ch.chunk_text or "").strip() for ch in chunks if (ch.chunk_text or "").strip()
        )
        if joined_text:
            return _synthesize_pdf_from_text(doc_title=doc_title, text=joined_text)

    chunks_by_page: dict[int, list[DocumentChunk]] = {}
    for ch in chunks:
        pno = ch.page_number if (ch.page_number and ch.page_number >= 1) else 1
        chunks_by_page.setdefault(pno, []).append(ch)

    pdf_doc = fitz.open()
    try:
        for pno in range(1, total_pages + 1):
            page_chunks = chunks_by_page.get(pno, [])
            page_w = _DEFAULT_A4_WIDTH
            page_h = _DEFAULT_A4_HEIGHT
            for ch in page_chunks:
                for b in _normalize_chunk_bounding_boxes(ch.bounding_boxes) or []:
                    bw = b.get("page_width")
                    bh = b.get("page_height")
                    if isinstance(bw, (int, float)) and bw > 100:
                        page_w = float(bw)
                    if isinstance(bh, (int, float)) and bh > 100:
                        page_h = float(bh)
                        break

            page = pdf_doc.new_page(width=page_w, height=page_h)
            _stamp_unicode_page_header(page, doc_title=doc_title, pno=pno, total_pages=total_pages)

            cursor_y = 64.0
            if not page_chunks:
                empty_rect = fitz.Rect(48, 80, page_w - 48, 160)
                page.insert_htmlbox(
                    empty_rect,
                    f"<p>(Trang {pno} không có phân đoạn văn bản trích xuất riêng)</p>",
                    css=_PDF_HEADER_CSS,
                )
                continue

            for idx, ch in enumerate(page_chunks):
                text = (ch.chunk_text or "").strip()
                if not text:
                    continue
                boxes = _normalize_chunk_bounding_boxes(ch.bounding_boxes) or []
                page_boxes = [
                    b
                    for b in boxes
                    if b.get("page") in (None, pno)
                    and all(isinstance(b.get(k), (int, float)) for k in ("x0", "y0", "x1", "y1"))
                ]

                if page_boxes:
                    b0 = page_boxes[0]
                    x0 = max(24.0, min(float(b0["x0"]), page_w - 60.0))
                    y0 = max(52.0, min(float(b0["y0"]), page_h - 60.0))
                    x1 = max(x0 + 60.0, min(float(b0["x1"]), page_w - 24.0))
                    y1 = max(y0 + 28.0, min(float(b0["y1"]), page_h - 24.0))
                    target_rect = fitz.Rect(x0, y0, x1, y1)
                else:
                    est_lines = max(2, min(18, (len(text) // 70) + text.count("\n") + 2))
                    box_h = max(36.0, est_lines * 13.5)
                    if cursor_y + box_h > page_h - 36.0:
                        cursor_y = max(56.0, min(cursor_y, page_h - box_h - 24.0))
                    target_rect = fitz.Rect(44.0, cursor_y, page_w - 44.0, min(page_h - 24.0, cursor_y + box_h))

                page.draw_rect(
                    target_rect,
                    color=(0.86, 0.89, 0.94),
                    fill=(0.985, 0.99, 1.0),
                    width=0.5,
                )
                inner_rect = fitz.Rect(
                    target_rect.x0 + 4,
                    target_rect.y0 + 3,
                    target_rect.x1 - 4,
                    target_rect.y1 - 3,
                )
                chunk_html = "<p>" + html.escape(text).replace("\n", "<br/>") + "</p>"
                page.insert_htmlbox(
                    inner_rect,
                    chunk_html,
                    css=_PDF_BOX_CSS,
                    scale_low=0.35,
                )
                cursor_y = max(cursor_y, target_rect.y1 + 12.0)
                if idx >= 40:
                    break

        return pdf_doc.tobytes()
    finally:
        pdf_doc.close()



_RAW_FILE_CACHE_MAX_ITEMS = 16
_RAW_FILE_CACHE_MAX_BYTES = 25 * 1024 * 1024
_RENDERED_PAGE_CACHE_MAX_ITEMS = 64
_CACHE_LOCK = threading.Lock()
_RAW_FILE_CACHE: OrderedDict[tuple[str, str], tuple[bytes, str]] = OrderedDict()
_RENDERED_PAGE_CACHE: OrderedDict[
    tuple[uuid.UUID, str, int, int, int, str], tuple[bytes, float, float, int]
] = OrderedDict()


def _lru_get(cache: OrderedDict[Any, Any], key: Any) -> Any | None:
    with _CACHE_LOCK:
        val = cache.get(key)
        if val is not None:
            cache.move_to_end(key)
        return val


def _lru_set(cache: OrderedDict[Any, Any], key: Any, value: Any, max_items: int) -> None:
    with _CACHE_LOCK:
        cache[key] = value
        cache.move_to_end(key)
        while len(cache) > max_items:
            cache.popitem(last=False)


def _render_page_bytes_sync(
    *,
    raw_bytes: bytes,
    resolved_mime: str,
    doc_title: str,
    page_number: int,
    clamped_dpi: int,
    fmt: Literal["png", "jpeg"],
    fallback_pdf_bytes: bytes | None = None,
) -> tuple[bytes, float, float, int]:
    """Render 1 trang PDF/Ảnh bằng PyMuPDF (chạy trong thread pool để không chặn event loop)."""
    import pymupdf as fitz

    filetype = "pdf"
    if resolved_mime.startswith("image/"):
        subtype = resolved_mime.split("/", 1)[1].lower()
        filetype = "jpeg" if subtype == "jpg" else subtype

    doc: Any = None
    try:
        if resolved_mime.startswith("text/"):
            decoded_text = raw_bytes.decode("utf-8", errors="replace").strip() if raw_bytes else ""
            if decoded_text:
                synth_pdf = _synthesize_pdf_from_text(doc_title=doc_title, text=decoded_text)
                doc = fitz.open(stream=synth_pdf, filetype="pdf")
            elif fallback_pdf_bytes is not None:
                doc = fitz.open(stream=fallback_pdf_bytes, filetype="pdf")
            else:
                raise ValueError("empty_text_document")
        else:
            try:
                doc = fitz.open(stream=raw_bytes, filetype=filetype)
            except Exception:
                if fallback_pdf_bytes is None:
                    raise
                doc = fitz.open(stream=fallback_pdf_bytes, filetype="pdf")

        total_pages = max(1, len(doc))
        page_idx = max(0, min(int(page_number) - 1, total_pages - 1))
        page = doc[page_idx]
        page_w = float(page.rect.width)
        page_h = float(page.rect.height)
        pix = page.get_pixmap(dpi=clamped_dpi, alpha=False)
        if fmt == "jpeg":
            img_bytes = pix.tobytes("jpeg", jpg_quality=85)
        else:
            img_bytes = pix.tobytes("png")
        return img_bytes, page_w, page_h, total_pages
    finally:
        if doc is not None:
            doc.close()


class WorkspaceService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        embedder: Embedder | None = None,
        storage: StorageClient | None = None,
    ):
        self.session = session
        self.workspaces = WorkspaceRepository(session)
        self.assignments = WorkspaceAssignmentRepository(session)
        self.source_documents = SourceDocumentRepository(session)
        self._embedder = embedder
        self._storage = storage

    def _get_storage(self) -> StorageClient:
        return self._storage or get_storage()


    async def assert_access(
        self, user: User, workspace_id: uuid.UUID, *, allow_admin: bool = False, allow_closed: bool = False
    ) -> Workspace:
        """`allow_closed`: chỉ cho API đọc (trang thẩm định hiển thị chỉ đọc khi hồ sơ đã đóng)."""

        ws = await self.workspaces.get(workspace_id)
        if ws is None:
            raise NotFoundError("Workspace không tồn tại")
        if ws.status == WorkspaceStatus.CLOSED and not allow_closed:
            raise ForbiddenError("Hồ sơ đã đóng, không còn quyền truy cập")
        if user.role == UserRole.ADMIN:
            if allow_admin:
                return ws
            raise ForbiddenError("Quản trị viên không thao tác thẩm định trong workspace")
        if ws.status not in (WorkspaceStatus.READY, WorkspaceStatus.CLOSED):
            raise ForbiddenError("Không gian làm việc chưa sẵn sàng, tài liệu đang được chuẩn bị")
        if await self.assignments.get_active(workspace_id, user.user_id) is None:
            raise ForbiddenError("Bạn không được phân công workspace này")
        return ws

    async def list_for_user(self, user: User) -> list[Workspace]:
        return await self.workspaces.list_assigned_to_analyst(user.user_id)

    async def create_workspace_for_application(
        self,
        application: CreditApplication,
        title: str,
        admin_id: uuid.UUID,
        analyst_id: uuid.UUID | None = None,
    ) -> tuple[Workspace, ApplicationStatus]:
    
        ws = await self.workspaces.get_by_application(application.application_id)
        if not ws:
            ws = Workspace(
                credit_application_id=application.application_id,
                title=title,
                status=WorkspaceStatus.CREATED,
            )
            
            ws = await self.workspaces.save_workspace(ws)

        application.status = ApplicationStatus.IN_PROCESSING

        # Phân công chuyên viên (nếu có)
        if analyst_id is not None:
            analyst_user = await self.session.get(User, analyst_id)
            if analyst_user is None:
                raise NotFoundError("Chuyên viên được phân công không tồn tại")
            if analyst_user.role != UserRole.ANALYST or not analyst_user.is_active:
                raise BadRequestError(
                    "Tài khoản được phân công phải có vai trò ANALYST và đang hoạt động"
                )

            current_assignments = await self.assignments.list(
                where=[
                    WorkspaceAssignment.workspace_id == ws.workspace_id,
                    WorkspaceAssignment.status == AssignmentStatus.ASSIGNED,
                ]
            )
            for ca in current_assignments:
                ca.status = AssignmentStatus.REVOKED
                ca.unassigned_at = datetime.now(UTC)

            new_assign = WorkspaceAssignment(
                workspace_id=ws.workspace_id,
                admin_id=admin_id,
                analyst_id=analyst_id,
                status=AssignmentStatus.ASSIGNED,
            )
            await self.assignments.add(new_assign, flush=True)

        # Gán workspace_id cho source_documents
        await self.session.execute(
            update(SourceDocument)
            .where(
                SourceDocument.application_id == application.application_id,
                SourceDocument.workspace_id.is_(None),
            )
            .values(workspace_id=ws.workspace_id)
        )

        # Đẩy task qua ARQ Worker (sync_dms) để xử lý tài liệu -> chuyển sang READY
        from app.workers.schemas import SyncDmsPayload

        try:
            await set_workspace_sync_state(
                ws.workspace_id,
                {
                    "workspace_id": str(ws.workspace_id),
                    "application_id": str(application.application_id),
                    "step": "Đang khởi tạo và đồng bộ tài liệu...",
                    "error_message": None,
                },
            )
            await enqueue_job_payload(
                SyncDmsPayload(
                    workspace_id=ws.workspace_id,
                    application_id=application.application_id,
                    triggered_by=admin_id,
                )
            )
            logger.info("enqueued_sync_dms_for_workspace", extra={"workspace_id": str(ws.workspace_id)})
        except Exception as e:
            err_msg = "Hệ thống xử lý tài liệu đang bận hoặc gián đoạn kết nối. Vui lòng thử lại sau."
            await set_workspace_sync_state(
                ws.workspace_id,
                {
                    "workspace_id": str(ws.workspace_id),
                    "application_id": str(application.application_id),
                    "step": "Tạm dừng xử lý",
                    "error_message": err_msg,
                },
            )
            logger.warning("enqueue_worker_task_failed", extra={"workspace_id": str(ws.workspace_id), "error": str(e)})

        return ws, application.status

    async def assign_analyst(
        self,
        *,
        workspace_id: uuid.UUID,
        admin_id: uuid.UUID,
        analyst_id: uuid.UUID | None,
    ) -> tuple[Workspace, User | None]:
        """Gán, đổi hoặc gỡ chuyên viên thẩm định cho một Workspace (có khóa dòng chống race condition)."""
        ws = await self.session.scalar(
            select(Workspace)
            .where(Workspace.workspace_id == workspace_id)
            .with_for_update()
        )
        if ws is None:
            raise NotFoundError("Workspace không tồn tại")
        if ws.status == WorkspaceStatus.CLOSED:
            raise ConflictError("Workspace đã đóng, không thể thay đổi phân công")

        current_assignments = await self.assignments.list(
            where=[
                WorkspaceAssignment.workspace_id == ws.workspace_id,
                WorkspaceAssignment.status == AssignmentStatus.ASSIGNED,
            ]
        )

        if analyst_id is None:
            now = datetime.now(UTC)
            for ca in current_assignments:
                ca.status = AssignmentStatus.REVOKED
                ca.unassigned_at = now
            return ws, None

        analyst_user = await self.session.get(User, analyst_id)
        if analyst_user is None:
            raise NotFoundError("Chuyên viên được phân công không tồn tại")
        if analyst_user.role != UserRole.ANALYST or not analyst_user.is_active:
            raise BadRequestError(
                "Tài khoản được phân công phải có vai trò ANALYST và đang hoạt động"
            )

        # Nếu chuyên viên này đang là người phụ trách duy nhất hiện tại → no-op, tránh tạo bản ghi trùng
        if len(current_assignments) == 1 and current_assignments[0].analyst_id == analyst_id:
            return ws, analyst_user

        now = datetime.now(UTC)
        for ca in current_assignments:
            ca.status = AssignmentStatus.REVOKED
            ca.unassigned_at = now

        new_assign = WorkspaceAssignment(
            workspace_id=ws.workspace_id,
            admin_id=admin_id,
            analyst_id=analyst_id,
            status=AssignmentStatus.ASSIGNED,
        )
        await self.assignments.add(new_assign, flush=True)
        return ws, analyst_user

    async def retry_workspace_processing(
        self,
        *,
        workspace: Workspace,
        admin_id: uuid.UUID,
        doc_id: uuid.UUID | None = None,
    ) -> str:
        """Kích hoạt chạy lại (Retry / Re-sync) cho toàn bộ Workspace hoặc 1 tài liệu bị lỗi."""
        from app.workers.schemas import IngestDocumentPayload, SyncDmsPayload

        if workspace.status == WorkspaceStatus.CLOSED:
            raise BadRequestError("Hồ sơ đã đóng, không thể xử lý lại")

        if doc_id is not None:
            source_doc = await self.session.scalar(
                select(SourceDocument).where(
                    SourceDocument.doc_id == doc_id,
                    SourceDocument.application_id == workspace.credit_application_id,
                )
            )
            if not source_doc:
                raise NotFoundError("Tài liệu nguồn không tồn tại trong hồ sơ này")

            if source_doc.workspace_id is None:
                source_doc.workspace_id = workspace.workspace_id
            await clear_document_error(source_doc.doc_id)

            if source_doc.content_id is not None:
                await clear_document_error(source_doc.content_id)
                await touch_ingest_heartbeat(source_doc.content_id, "retry_queued")
                await self.session.execute(
                    update(DocumentContent)
                    .where(DocumentContent.content_id == source_doc.content_id)
                    .values(status=DocumentProcessingStatus.PENDING)
                )
                await self.session.flush()
                try:
                    await enqueue_job_payload(
                        IngestDocumentPayload(content_id=source_doc.content_id, force=True)
                    )
                except Exception as e:
                    logger.warning(
                        "retry_ingest_enqueue_failed",
                        extra={"content_id": str(source_doc.content_id), "error": str(e)},
                    )
                    raise BadRequestError(
                        "Không thể kích hoạt xử lý lại tài liệu lúc này. Vui lòng thử lại sau."
                    ) from e
                return f"Đã yêu cầu xử lý lại tài liệu '{source_doc.doc_title}'."

        # Retry toàn bộ hồ sơ (hoặc tài liệu chưa tải được từ DMS)
        cids = list(
            (
                await self.session.scalars(
                    select(SourceDocument.content_id).where(
                        SourceDocument.application_id == workspace.credit_application_id,
                        SourceDocument.content_id.is_not(None),
                    )
                )
            ).all()
        )
        if cids:
            await self.session.execute(
                update(DocumentContent)
                .where(
                    DocumentContent.content_id.in_(cids),
                    DocumentContent.status == DocumentProcessingStatus.FAILED,
                )
                .values(status=DocumentProcessingStatus.PENDING)
            )
            for cid in cids:
                if cid:
                    await clear_document_error(cid)
                    await touch_ingest_heartbeat(cid, "retry_queued")
        await self.session.flush()

        await set_workspace_sync_state(
            workspace.workspace_id,
            {
                "workspace_id": str(workspace.workspace_id),
                "application_id": str(workspace.credit_application_id),
                "step": "Đang đồng bộ và xử lý lại tài liệu...",
                "error_message": None,
            },
        )
        await publish_workspace_event(
            {
                "type": "workspace_progress",
                "workspace_id": str(workspace.workspace_id),
                "application_id": str(workspace.credit_application_id),
                "workspace_status": workspace.status.value,
                "step": "Đang đồng bộ và xử lý lại tài liệu...",
            }
        )
        try:
            await enqueue_job_payload(
                SyncDmsPayload(
                    workspace_id=workspace.workspace_id,
                    application_id=workspace.credit_application_id,
                    triggered_by=admin_id,
                    force=True,
                )
            )
        except Exception as e:
            err_msg = "Hệ thống xử lý tài liệu đang bận hoặc gián đoạn kết nối. Vui lòng thử lại sau."
            await set_workspace_sync_state(
                workspace.workspace_id,
                {
                    "workspace_id": str(workspace.workspace_id),
                    "application_id": str(workspace.credit_application_id),
                    "step": "Tạm dừng xử lý",
                    "error_message": err_msg,
                },
            )
            raise BadRequestError(err_msg) from e
        return "Đã bắt đầu xử lý lại tài liệu hồ sơ."

    # ── API Tài liệu Gốc, Hybrid Search & Render Trang PDF Vật lý (UC-05b & UC-07) ──

    async def verify_accessible_document(
        self,
        workspace_id: uuid.UUID,
        content_id: uuid.UUID,
    ) -> tuple[DocumentContent, WorkspaceDocumentItemOut]:
        """Kiểm tra cô lập dữ liệu: `content_id` bắt buộc thuộc `SourceDocument` của `workspace_id`
        hiện tại hoặc thuộc `KnowledgeDocumentVersion` đang còn hiệu lực.
        """
        # 1. Kiểm tra trong SourceDocument của workspace_id hiện tại
        ws_stmt = (
            select(SourceDocument, DocumentContent)
            .join(DocumentContent, SourceDocument.content_id == DocumentContent.content_id)
            .where(
                SourceDocument.workspace_id == workspace_id,
                SourceDocument.content_id == content_id,
            )
            .order_by(SourceDocument.synced_at.desc())
            .limit(1)
        )
        ws_res = await self.session.execute(ws_stmt)
        ws_row = ws_res.first() if ws_res is not None else None
        if inspect.isawaitable(ws_row):
            ws_row = await ws_row

        if ws_row is not None:
            src_doc: SourceDocument = ws_row[0]
            doc_content: DocumentContent = ws_row[1]
            meta = WorkspaceDocumentItemOut(
                doc_id=src_doc.doc_id,
                content_id=doc_content.content_id,
                doc_title=src_doc.doc_title,
                document_type=src_doc.document_type,
                source_scope="WORKSPACE",
                mime_type=doc_content.mime_type,
                file_size_bytes=doc_content.file_size_bytes,
                page_count=doc_content.page_count,
                status=doc_content.status,
                ocr_summary=doc_content.ocr_summary,
                version_number=None,
                effective_date=None,
                synced_at=src_doc.synced_at,
            )
            return doc_content, meta

        # 2. Kiểm tra trong KnowledgeDocumentVersion đang còn hiệu lực
        # (giữ cho phép xem theo content_id của phiên bản cũ để đối chiếu citation/audit)
        current_date = func.current_date()
        kn_stmt = (
            select(
                KnowledgeDocumentVersion,
                KnowledgeCategory.title.label("category_title"),
                DocumentContent,
            )
            .join(
                KnowledgeDocument,
                KnowledgeDocumentVersion.knowledge_document_id == KnowledgeDocument.doc_id,
            )
            .join(
                KnowledgeCategory,
                KnowledgeDocument.knowledge_category_id
                == KnowledgeCategory.knowledge_category_id,
            )
            .join(
                DocumentContent,
                KnowledgeDocumentVersion.content_id == DocumentContent.content_id,
            )
            .where(
                KnowledgeDocumentVersion.content_id == content_id,
                or_(
                    KnowledgeDocumentVersion.effective_date.is_(None),
                    KnowledgeDocumentVersion.effective_date <= current_date,
                ),
                or_(
                    KnowledgeDocumentVersion.expiry_date.is_(None),
                    KnowledgeDocumentVersion.expiry_date >= current_date,
                ),
            )
            .order_by(KnowledgeDocumentVersion.version_number.desc())
            .limit(1)
        )
        kn_res = await self.session.execute(kn_stmt)
        kn_row = kn_res.first() if kn_res is not None else None
        if inspect.isawaitable(kn_row):
            kn_row = await kn_row

        if kn_row is not None:
            ver: KnowledgeDocumentVersion = kn_row[0]
            cat_title: str | None = kn_row[1]
            doc_content = kn_row[2]
            meta = WorkspaceDocumentItemOut(
                doc_id=ver.knowledge_document_id,
                content_id=doc_content.content_id,
                doc_title=ver.title,
                document_type=cat_title,
                source_scope="KNOWLEDGE",
                mime_type=doc_content.mime_type,
                file_size_bytes=doc_content.file_size_bytes,
                page_count=doc_content.page_count,
                status=doc_content.status,
                ocr_summary=doc_content.ocr_summary,
                version_number=ver.version_number,
                effective_date=ver.effective_date.isoformat() if ver.effective_date else None,
                synced_at=ver.updated_at,
            )
            return doc_content, meta

        raise ForbiddenError("Tài liệu không thuộc phạm vi hồ sơ vay hiện tại.")

    async def list_workspace_documents(
        self,
        workspace: Workspace,
    ) -> WorkspaceDocumentListResponse:
        """Liệt kê danh sách tài liệu Hồ sơ vay DMS (`workspace_documents`) và
        văn bản Quy định nội bộ đang còn hiệu lực (`knowledge_documents`) cho Chuyên viên (UC-05b).
        """
        ws_stmt = (
            select(SourceDocument, DocumentContent)
            .outerjoin(
                DocumentContent,
                SourceDocument.content_id == DocumentContent.content_id,
            )
            .where(SourceDocument.workspace_id == workspace.workspace_id)
            .order_by(SourceDocument.synced_at.desc())
        )
        ws_res = await self.session.execute(ws_stmt)
        ws_rows = ws_res.all() if ws_res is not None else []
        if inspect.isawaitable(ws_rows):
            ws_rows = await ws_rows

        workspace_docs: list[WorkspaceDocumentItemOut] = []
        for row in ws_rows:
            src_doc: SourceDocument = row[0]
            content: DocumentContent | None = row[1]
            workspace_docs.append(
                WorkspaceDocumentItemOut(
                    doc_id=src_doc.doc_id,
                    content_id=src_doc.content_id,
                    doc_title=src_doc.doc_title,
                    document_type=src_doc.document_type,
                    source_scope="WORKSPACE",
                    mime_type=content.mime_type if content is not None else None,
                    file_size_bytes=content.file_size_bytes if content is not None else None,
                    page_count=content.page_count if content is not None else None,
                    status=content.status if content is not None else None,
                    ocr_summary=content.ocr_summary if content is not None else None,
                    version_number=None,
                    effective_date=None,
                    synced_at=src_doc.synced_at,
                )
            )

        current_date = func.current_date()
        latest_sub = (
            select(
                KnowledgeDocumentVersion.knowledge_document_id.label("doc_id"),
                func.max(KnowledgeDocumentVersion.version_number).label("max_ver"),
            )
            .group_by(KnowledgeDocumentVersion.knowledge_document_id)
            .subquery()
        )
        kn_stmt = (
            select(
                KnowledgeDocumentVersion,
                KnowledgeCategory.title.label("category_title"),
                DocumentContent,
            )
            .join(
                latest_sub,
                (KnowledgeDocumentVersion.knowledge_document_id == latest_sub.c.doc_id)
                & (KnowledgeDocumentVersion.version_number == latest_sub.c.max_ver),
            )
            .join(
                KnowledgeDocument,
                KnowledgeDocumentVersion.knowledge_document_id == KnowledgeDocument.doc_id,
            )
            .join(
                KnowledgeCategory,
                KnowledgeDocument.knowledge_category_id
                == KnowledgeCategory.knowledge_category_id,
            )
            .join(
                DocumentContent,
                KnowledgeDocumentVersion.content_id == DocumentContent.content_id,
            )
            .where(
                or_(
                    KnowledgeDocumentVersion.effective_date.is_(None),
                    KnowledgeDocumentVersion.effective_date <= current_date,
                ),
                or_(
                    KnowledgeDocumentVersion.expiry_date.is_(None),
                    KnowledgeDocumentVersion.expiry_date >= current_date,
                ),
            )
            .order_by(KnowledgeDocumentVersion.updated_at.desc())
        )
        kn_res = await self.session.execute(kn_stmt)
        kn_rows = kn_res.all() if kn_res is not None else []
        if inspect.isawaitable(kn_rows):
            kn_rows = await kn_rows

        knowledge_docs: list[WorkspaceDocumentItemOut] = []
        for row in kn_rows:
            ver: KnowledgeDocumentVersion = row[0]
            cat_title: str | None = row[1]
            content = row[2]
            knowledge_docs.append(
                WorkspaceDocumentItemOut(
                    doc_id=ver.knowledge_document_id,
                    content_id=ver.content_id,
                    doc_title=ver.title,
                    document_type=cat_title,
                    source_scope="KNOWLEDGE",
                    mime_type=content.mime_type if content is not None else None,
                    file_size_bytes=content.file_size_bytes if content is not None else None,
                    page_count=content.page_count if content is not None else None,
                    status=content.status if content is not None else None,
                    ocr_summary=content.ocr_summary if content is not None else None,
                    version_number=ver.version_number,
                    effective_date=ver.effective_date.isoformat() if ver.effective_date else None,
                    synced_at=ver.updated_at,
                )
            )

        return WorkspaceDocumentListResponse(
            workspace_id=workspace.workspace_id,
            workspace_documents=workspace_docs,
            knowledge_documents=knowledge_docs,
        )

    async def search_workspace_documents(
        self,
        workspace: Workspace,
        *,
        query: str,
        scope: Literal["all", "workspace", "knowledge"] = "all",
        doc_id: uuid.UUID | None = None,
        top_k: int = 10,
    ) -> WorkspaceDocumentSearchResponse:
        """Tìm kiếm lai Hybrid Search (Vector + Keyword Rescue + Accounting Expansion) cho Chuyên viên (UC-05b).
        Trả về kèm `bounding_boxes` và `paragraph_index` của từng `DocumentChunk` để Frontend vẽ Highlight tọa độ.
        """
        clean_query = (query or "").strip()
        if not clean_query:
            raise BadRequestError("Từ khóa tìm kiếm không được để trống.")

        norm_scope: Literal["all", "workspace", "knowledge"]
        raw_scope = (scope or "all").strip().lower()
        if raw_scope == "workspace":
            norm_scope = "workspace"
        elif raw_scope == "knowledge":
            norm_scope = "knowledge"
        elif raw_scope == "all":
            norm_scope = "all"
        else:
            raise BadRequestError(
                f"Tham số 'scope' không hợp lệ: '{scope}'. Chỉ chấp nhận 'all', 'workspace', hoặc 'knowledge'."
            )

        clamped_top_k = max(1, min(int(top_k), 20))

        # Bước 1: Phân giải tập content_ids hợp lệ trong phạm vi Workspace & Knowledge Base
        content_meta_map = await resolve_content_meta_map(
            self.session,
            workspace_id=workspace.workspace_id,
            scope=norm_scope,
            doc_id=doc_id,
        )
        if not content_meta_map:
            return WorkspaceDocumentSearchResponse(
                query=clean_query,
                scope=norm_scope,
                total_found=0,
                results=[],
            )

        valid_content_ids = list(content_meta_map.keys())
        use_accounting_expansion = norm_scope != "knowledge"

        # Bước 2: Hybrid Search (Vector Search với Accounting Expansion + Keyword/ASCII Rescue)
        vector_query = _expand_query_for_embedding(clean_query) if use_accounting_expansion else clean_query
        vector_hits: list[ChunkHit] = []
        try:
            ks = KnowledgeService(self.session, embedder=self._embedder)
            raw_vector_hits = await ks.search(
                vector_query,
                content_ids=valid_content_ids,
                top_k=clamped_top_k,
            )
            vector_hits = [
                h
                for h in raw_vector_hits
                if h.distance is None or h.distance <= MAX_VECTOR_DISTANCE_THRESHOLD
            ]
        except Exception:
            vector_hits = []

        seen_chunk_ids: set[uuid.UUID] = {h.chunk.chunk_id for h in vector_hits}

        kw_chunks: list[DocumentChunk] = []
        try:
            kw_chunks = await keyword_fallback_search(
                self.session,
                query=clean_query,
                content_ids=valid_content_ids,
                exclude_chunk_ids=seen_chunk_ids,
                limit=clamped_top_k,
                enable_accounting_expansion=use_accounting_expansion,
            )
        except Exception:
            kw_chunks = []

        merged_hits = merge_hybrid_hits(
            vector_hits=vector_hits,
            keyword_chunks=kw_chunks,
            query=clean_query,
            top_k=clamped_top_k,
            enable_financial_signals=norm_scope != "knowledge",
            enable_legal_signals=norm_scope != "workspace",
        )

        # Bước 3: Đóng gói kết quả kèm bounding_boxes và paragraph_index
        results: list[WorkspaceDocumentSearchHitOut] = []
        for hit in merged_hits:
            meta = content_meta_map.get(hit.chunk.content_id)
            if meta is None:
                continue
            scope_upper: DocumentScopeLiteral = (
                "WORKSPACE" if meta.source_scope.lower() == "workspace" else "KNOWLEDGE"
            )
            results.append(
                WorkspaceDocumentSearchHitOut(
                    chunk_id=hit.chunk.chunk_id,
                    content_id=hit.chunk.content_id,
                    doc_id=meta.doc_id,
                    doc_title=meta.doc_title,
                    document_type=meta.document_type,
                    source_scope=scope_upper,
                    page_number=hit.chunk.page_number,
                    paragraph_index=hit.chunk.paragraph_index,
                    chunk_text=hit.chunk.chunk_text,
                    bounding_boxes=_normalize_chunk_bounding_boxes(hit.chunk.bounding_boxes),
                    distance=round(float(hit.distance), 4) if hit.distance is not None else None,
                )
            )

        return WorkspaceDocumentSearchResponse(
            query=clean_query,
            scope=norm_scope,
            total_found=len(results),
            results=results,
        )

    async def _list_chunks_for_content(self, content_id: uuid.UUID) -> list[DocumentChunk]:
        stmt = (
            select(DocumentChunk)
            .where(DocumentChunk.content_id == content_id, DocumentChunk.is_current())
            .order_by(
                DocumentChunk.page_number.asc().nulls_last(),
                DocumentChunk.paragraph_index.asc().nulls_last(),
            )
        )
        scalars = await self.session.scalars(stmt)
        if scalars is None:
            return []
        rows = scalars.all()
        if inspect.isawaitable(rows):
            rows = await rows
        return list(rows) if isinstance(rows, Sequence) else []

    async def get_workspace_document_chunks(
        self,
        workspace: Workspace,
        content_id: uuid.UUID,
    ) -> WorkspaceDocumentChunksOut:
        """Lấy metadata tài liệu và danh sách toàn bộ `DocumentChunk` theo thứ tự trang & đoạn (UC-05b / UC-07)."""
        doc_content, meta = await self.verify_accessible_document(workspace.workspace_id, content_id)
        chunks = await self._list_chunks_for_content(content_id)

        chunk_items = [
            WorkspaceChunkItemOut(
                chunk_id=ch.chunk_id,
                content_id=ch.content_id,
                page_number=ch.page_number,
                paragraph_index=ch.paragraph_index,
                chunk_text=ch.chunk_text,
                bounding_boxes=_normalize_chunk_bounding_boxes(ch.bounding_boxes),
            )
            for ch in chunks
        ]

        max_chunk_page = max((ch.page_number or 1 for ch in chunks), default=1)
        resolved_page_count = doc_content.page_count or (max_chunk_page if chunks else 1)

        return WorkspaceDocumentChunksOut(
            content_id=content_id,
            doc_id=meta.doc_id,
            doc_title=meta.doc_title,
            document_type=meta.document_type,
            source_scope=meta.source_scope,
            mime_type=doc_content.mime_type,
            page_count=resolved_page_count,
            has_physical_file=True,
            chunks=chunk_items,
        )

    async def get_workspace_document_ocr_page(
        self,
        workspace: Workspace,
        content_id: uuid.UUID,
        *,
        page: int,
    ) -> WorkspaceDocumentOcrPageResponse:
        """Một trang kết quả OCR của lần xử lý hiện hành (OCR Hub - xem song song)."""
        doc_content, _ = await self.verify_accessible_document(workspace.workspace_id, content_id)
        response = WorkspaceDocumentOcrPageResponse(
            content_id=content_id,
            available=False,
            media_kind=_media_kind(doc_content.mime_type),
            review_confidence_threshold=get_settings().ocr_review_confidence_threshold,
            ocr_summary=doc_content.ocr_summary,
        )

        ingestion = IngestionService(self.session, storage=self._get_storage())
        version = doc_content.processing_version
        manifest, page_data = await ingestion.load_ocr_manifest_and_page(content_id, page, version)
        if manifest is None:
            return response
        if page > manifest["page_count"]:
            raise NotFoundError(f"Tài liệu không có trang {page}.")
        if page_data is None:
            return response

        response.available = True
        response.schema_version = manifest.get("schema_version")
        response.page_count = manifest["page_count"]
        response.page = OcrPageOut.model_validate(page_data)
        return response

    async def _load_or_synthesize_raw_file_bytes(
        self,
        doc_content: DocumentContent,
        doc_title: str,
    ) -> tuple[bytes, str]:
        """Đọc bytes của tệp gốc từ MinIO; nếu là URI seed (`s3://seed/...`) hoặc tệp chưa tồn tại trên MinIO,
        tự động dùng PyMuPDF dựng tài liệu PDF chuẩn A4 từ các `DocumentChunk` trong DB.
        """
        raw_uri = (doc_content.raw_storage_uri or "").strip()
        mime_type = (doc_content.mime_type or "application/pdf").split(";", 1)[0].strip().lower()

        if raw_uri and not raw_uri.startswith("s3://seed/"):
            cache_key = (raw_uri, doc_content.content_hash or str(doc_content.content_id))
            if self._storage is None:
                cached = _lru_get(_RAW_FILE_CACHE, cache_key)
                if cached is not None:
                    return cached
            try:
                raw_bytes = await self._get_storage().get_object(raw_uri)
                if raw_bytes:
                    resolved = (raw_bytes, mime_type or "application/pdf")
                    if self._storage is None and len(raw_bytes) <= _RAW_FILE_CACHE_MAX_BYTES:
                        _lru_set(_RAW_FILE_CACHE, cache_key, resolved, _RAW_FILE_CACHE_MAX_ITEMS)
                    return resolved
            except Exception as exc:
                logger.info(
                    "workspace_doc_raw_storage_fallback_to_synthesized_pdf",
                    extra={
                        "content_id": str(doc_content.content_id),
                        "raw_storage_uri": raw_uri,
                        "reason": str(exc),
                    },
                )

        chunks = await self._list_chunks_for_content(doc_content.content_id)
        pdf_bytes = _synthesize_pdf_from_chunks(
            doc_title=doc_title,
            chunks=chunks,
            declared_page_count=doc_content.page_count,
        )
        return pdf_bytes, "application/pdf"

    async def get_workspace_document_raw_file(
        self,
        workspace: Workspace,
        content_id: uuid.UUID,
    ) -> tuple[bytes, str, str]:
        """Trả về `(file_bytes, mime_type, safe_filename)` của tệp vật lý gốc cho Chuyên viên."""
        doc_content, meta = await self.verify_accessible_document(workspace.workspace_id, content_id)
        file_bytes, resolved_mime = await self._load_or_synthesize_raw_file_bytes(
            doc_content,
            meta.doc_title,
        )
        filename = _build_safe_ascii_filename(meta.doc_title, content_id, resolved_mime)
        return file_bytes, resolved_mime, filename

    async def render_workspace_document_page_png(
        self,
        workspace: Workspace,
        content_id: uuid.UUID,
        *,
        page_number: int = 1,
        dpi: int = 150,
        fmt: Literal["png", "jpeg"] = "png",
    ) -> tuple[bytes, float, float, int]:
        """Render trang `page_number` của tệp PDF/Ảnh vật lý gốc ra ảnh PNG/JPEG chất lượng cao bằng PyMuPDF.
        Trả về `(img_bytes, page_width_pt, page_height_pt, total_pages)` để Frontend phủ lớp Highlight `bounding_boxes`.
        """
        doc_content, meta = await self.verify_accessible_document(workspace.workspace_id, content_id)
        clamped_dpi = max(72, min(int(dpi), 240))
        render_cache_key = (
            content_id,
            doc_content.content_hash or "",
            int(doc_content.processing_version or 0),
            int(page_number),
            clamped_dpi,
            fmt,
        )
        if self._storage is None:
            cached = _lru_get(_RENDERED_PAGE_CACHE, render_cache_key)
            if cached is not None:
                return cached

        raw_bytes, resolved_mime = await self._load_or_synthesize_raw_file_bytes(
            doc_content,
            meta.doc_title,
        )

        try:
            result = await asyncio.to_thread(
                _render_page_bytes_sync,
                raw_bytes=raw_bytes,
                resolved_mime=resolved_mime,
                doc_title=meta.doc_title,
                page_number=page_number,
                clamped_dpi=clamped_dpi,
                fmt=fmt,
            )
        except Exception:
            chunks = await self._list_chunks_for_content(content_id)
            synth_pdf = _synthesize_pdf_from_chunks(
                doc_title=meta.doc_title,
                chunks=chunks,
                declared_page_count=doc_content.page_count,
            )
            result = await asyncio.to_thread(
                _render_page_bytes_sync,
                raw_bytes=raw_bytes,
                resolved_mime=resolved_mime,
                doc_title=meta.doc_title,
                page_number=page_number,
                clamped_dpi=clamped_dpi,
                fmt=fmt,
                fallback_pdf_bytes=synth_pdf,
            )

        if self._storage is None:
            _lru_set(_RENDERED_PAGE_CACHE, render_cache_key, result, _RENDERED_PAGE_CACHE_MAX_ITEMS)
        return result

