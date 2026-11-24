"""Unit tests cho Giai đoạn 2: API Tài liệu Gốc, Hybrid Search & Render Trang PDF Vật lý (UC-05b & UC-07)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pymupdf as fitz
import pytest

from app.core.enums import DocumentProcessingStatus, WorkspaceStatus
from app.core.exceptions import BadRequestError, ForbiddenError
from app.modules.knowledge.models import (
    DocumentChunk,
    DocumentContent,
    KnowledgeDocumentVersion,
)
from app.modules.knowledge.repositories.knowledge_repository import ChunkHit
from app.modules.workspace.controllers.workspace_controller import (
    get_workspace_document_chunks,
    get_workspace_document_file,
    list_workspace_documents,
    render_workspace_document_page,
    search_workspace_documents,
)
from app.modules.workspace.models import SourceDocument, Workspace
from app.modules.workspace.services.workspace_service import WorkspaceService


class _DummyExecResult:
    def __init__(self, rows=None, first_row=None):
        self._rows = rows if rows is not None else []
        self._first_row = first_row

    def all(self):
        return self._rows

    def first(self):
        if self._first_row is not None:
            return self._first_row
        return self._rows[0] if self._rows else None


class _DummyScalars:
    def __init__(self, items):
        self._items = items

    def all(self):
        return self._items


@pytest.mark.asyncio
async def test_verify_accessible_document_isolation():
    """Kiểm tra cô lập dữ liệu tài liệu:
    - Thuộc SourceDocument của workspace hiện tại -> WORKSPACE
    - Thuộc KnowledgeDocumentVersion đang hiệu lực -> KNOWLEDGE
    - Thuộc workspace khác hoặc không tồn tại -> ForbiddenError
    """
    ws_id = uuid.uuid4()
    ws_content_id = uuid.uuid4()
    kb_content_id = uuid.uuid4()
    foreign_content_id = uuid.uuid4()
    now = datetime.now(UTC)

    src_doc = SourceDocument(
        doc_id=uuid.uuid4(),
        application_id=uuid.uuid4(),
        workspace_id=ws_id,
        content_id=ws_content_id,
        doc_title="BCTC Kiểm toán 2025.pdf",
        document_type="BCTC",
        source_url="s3://dms/bctc-2025.pdf",
        synced_at=now,
    )
    ws_content = DocumentContent(
        content_id=ws_content_id,
        content_hash="a" * 64,
        mime_type="application/pdf",
        raw_storage_uri="s3://credit-docs/raw/bctc-2025.pdf",
        file_size_bytes=245_000,
        page_count=12,
        status=DocumentProcessingStatus.INDEXED,
    )

    kb_ver = KnowledgeDocumentVersion(
        version_id=uuid.uuid4(),
        knowledge_document_id=uuid.uuid4(),
        content_id=kb_content_id,
        version_number=2,
        title="Quy chế cho vay KHDN 2025.pdf",
        effective_date=date(2025, 1, 1),
        expiry_date=date(2027, 12, 31),
        updated_at=now,
    )
    kb_content = DocumentContent(
        content_id=kb_content_id,
        content_hash="b" * 64,
        mime_type="application/pdf",
        raw_storage_uri="s3://credit-docs/raw/policy-2025.pdf",
        file_size_bytes=512_000,
        page_count=25,
        status=DocumentProcessingStatus.INDEXED,
    )

    session = AsyncMock()
    svc = WorkspaceService(session)

    # 1. Tài liệu thuộc WORKSPACE
    session.execute = AsyncMock(
        return_value=_DummyExecResult(first_row=(src_doc, ws_content))
    )
    content_1, meta_1 = await svc.verify_accessible_document(ws_id, ws_content_id)
    assert content_1.content_id == ws_content_id
    assert meta_1.doc_id == src_doc.doc_id
    assert meta_1.source_scope == "WORKSPACE"
    assert meta_1.doc_title == "BCTC Kiểm toán 2025.pdf"
    assert meta_1.page_count == 12

    # 2. Tài liệu thuộc KNOWLEDGE đang hiệu lực
    session.execute = AsyncMock(
        side_effect=[
            _DummyExecResult(first_row=None),  # Không nằm trong SourceDocument của workspace
            _DummyExecResult(first_row=(kb_ver, "Chính sách tín dụng", kb_content)),
        ]
    )
    content_2, meta_2 = await svc.verify_accessible_document(ws_id, kb_content_id)
    assert content_2.content_id == kb_content_id
    assert meta_2.doc_id == kb_ver.knowledge_document_id
    assert meta_2.source_scope == "KNOWLEDGE"
    assert meta_2.document_type == "Chính sách tín dụng"
    assert meta_2.version_number == 2
    assert meta_2.effective_date == "2025-01-01"

    # 3. Tài liệu của Workspace khác -> ForbiddenError
    session.execute = AsyncMock(
        side_effect=[
            _DummyExecResult(first_row=None),
            _DummyExecResult(first_row=None),
        ]
    )
    with pytest.raises(ForbiddenError, match="Tài liệu không thuộc phạm vi hồ sơ vay hiện tại"):
        await svc.verify_accessible_document(ws_id, foreign_content_id)


@pytest.mark.asyncio
async def test_list_and_search_workspace_documents_uc05b(monkeypatch: pytest.MonkeyPatch):
    """Kiểm thử `GET /workspaces/{id}/documents` và `GET /workspaces/{id}/documents/search` (scope='all')."""
    ws_id = uuid.uuid4()
    app_id = uuid.uuid4()
    now = datetime.now(UTC)
    ws = Workspace(
        workspace_id=ws_id,
        credit_application_id=app_id,
        title="Hồ sơ Thép Hòa Bình",
        status=WorkspaceStatus.READY,
        created_at=now,
    )

    ws_content_id = uuid.uuid4()
    ws_doc_id = uuid.uuid4()
    kb_content_id = uuid.uuid4()
    kb_doc_id = uuid.uuid4()

    src_doc = SourceDocument(
        doc_id=ws_doc_id,
        application_id=app_id,
        workspace_id=ws_id,
        content_id=ws_content_id,
        doc_title="BCTC Kiểm toán 2025 - Thép Hòa Bình.pdf",
        document_type="BCTC",
        source_url="s3://dms/bctc.pdf",
        synced_at=now,
    )
    ws_content = DocumentContent(
        content_id=ws_content_id,
        content_hash="1" * 64,
        mime_type="application/pdf",
        raw_storage_uri="s3://seed/bctc.pdf",
        file_size_bytes=128_000,
        page_count=10,
        status=DocumentProcessingStatus.INDEXED,
    )

    kb_ver = KnowledgeDocumentVersion(
        version_id=uuid.uuid4(),
        knowledge_document_id=kb_doc_id,
        content_id=kb_content_id,
        version_number=1,
        title="Quy định Tỷ lệ LTV Tài sản bảo đảm 2025.pdf",
        effective_date=date(2025, 1, 1),
        expiry_date=None,
        updated_at=now,
    )
    kb_content = DocumentContent(
        content_id=kb_content_id,
        content_hash="2" * 64,
        mime_type="application/pdf",
        raw_storage_uri="s3://seed/ltv.pdf",
        file_size_bytes=96_000,
        page_count=6,
        status=DocumentProcessingStatus.INDEXED,
    )

    session = AsyncMock()
    session.execute = AsyncMock(
        side_effect=[
            _DummyExecResult(rows=[(src_doc, ws_content)]),
            _DummyExecResult(rows=[(kb_ver, "Quy định TSBĐ", kb_content)]),
        ]
    )

    # 1. Test list_workspace_documents qua controller
    list_resp = await list_workspace_documents(ws=ws, session=session)
    assert list_resp.workspace_id == ws_id
    assert len(list_resp.workspace_documents) == 1
    assert list_resp.workspace_documents[0].doc_id == ws_doc_id
    assert list_resp.workspace_documents[0].source_scope == "WORKSPACE"
    assert list_resp.workspace_documents[0].page_count == 10
    assert len(list_resp.knowledge_documents) == 1
    assert list_resp.knowledge_documents[0].doc_id == kb_doc_id
    assert list_resp.knowledge_documents[0].source_scope == "KNOWLEDGE"
    assert list_resp.knowledge_documents[0].document_type == "Quy định TSBĐ"

    # 2. Test search_workspace_documents (Hybrid Search: Vector + Keyword Rescue, trả kèm bounding_boxes)
    chunk_ws = DocumentChunk(
        chunk_id=uuid.uuid4(),
        content_id=ws_content_id,
        chunk_text="Thuyết minh số 15: Vay và nợ thuê tài chính ngắn hạn là 150 tỷ đồng.",
        page_number=7,
        paragraph_index=3,
        bounding_boxes=[
            {
                "page": 7,
                "x0": 58.0,
                "y0": 210.0,
                "x1": 535.0,
                "y1": 285.0,
                "page_width": 595.28,
                "page_height": 841.89,
            }
        ],
    )
    chunk_kb = DocumentChunk(
        chunk_id=uuid.uuid4(),
        content_id=kb_content_id,
        chunk_text="Điều 8: Tỷ lệ cho vay tối đa trên giá trị TSBĐ (LTV) là 70%.",
        page_number=3,
        paragraph_index=1,
        bounding_boxes=[
            {
                "page": 3,
                "x0": 72.0,
                "y0": 140.0,
                "x1": 520.0,
                "y1": 195.0,
                "page_width": 595.28,
                "page_height": 841.89,
            }
        ],
    )

    session.execute = AsyncMock(
        side_effect=[
            # _resolve_content_meta_map: workspace query
            _DummyExecResult(
                rows=[
                    SimpleNamespace(
                        content_id=ws_content_id,
                        doc_id=ws_doc_id,
                        doc_title=src_doc.doc_title,
                        document_type="BCTC",
                    )
                ]
            ),
            # _resolve_content_meta_map: knowledge query
            _DummyExecResult(
                rows=[
                    SimpleNamespace(
                        content_id=kb_content_id,
                        doc_id=kb_doc_id,
                        doc_title=kb_ver.title,
                        category_title="Quy định TSBĐ",
                    )
                ]
            ),
        ]
    )
    session.scalars = AsyncMock(return_value=_DummyScalars([chunk_kb]))

    async def fake_ks_search(self, query: str, *, content_ids=None, top_k: int = 8):
        return [ChunkHit(chunk=chunk_ws, distance=0.2145)]

    monkeypatch.setattr(
        "app.modules.workspace.services.workspace_service.KnowledgeService.search",
        fake_ks_search,
    )

    search_resp = await search_workspace_documents(
        q="nợ vay ngắn hạn và LTV",
        scope="all",
        doc_id=None,
        top_k=10,
        ws=ws,
        session=session,
    )
    assert search_resp.query == "nợ vay ngắn hạn và LTV"
    assert search_resp.scope == "all"
    assert search_resp.total_found == 2
    assert len(search_resp.results) == 2

    hit0 = search_resp.results[0]
    assert hit0.chunk_id == chunk_ws.chunk_id
    assert hit0.content_id == ws_content_id
    assert hit0.source_scope == "WORKSPACE"
    assert hit0.page_number == 7
    assert hit0.paragraph_index == 3
    assert hit0.distance == 0.2145
    assert hit0.bounding_boxes is not None
    assert hit0.bounding_boxes[0]["x0"] == 58.0

    hit1 = search_resp.results[1]
    assert hit1.chunk_id == chunk_kb.chunk_id
    assert hit1.content_id == kb_content_id
    assert hit1.source_scope == "KNOWLEDGE"
    assert hit1.page_number == 3
    assert hit1.bounding_boxes is not None
    assert hit1.bounding_boxes[0]["page"] == 3

    # Kiểm tra lỗi query rỗng hoặc scope sai
    svc = WorkspaceService(session)
    with pytest.raises(BadRequestError):
        await svc.search_workspace_documents(ws, query="   ")
    with pytest.raises(BadRequestError):
        await svc.search_workspace_documents(ws, query="vốn", scope="invalid")  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_chunks_raw_file_and_render_page_png_with_seed_fallback_and_real_pdf():
    """Kiểm thử 3 endpoints xem tài liệu gốc & render trang PDF vật lý (UC-05b & UC-07):
    1. `GET /workspaces/{id}/documents/{content_id}/chunks`
    2. `GET /workspaces/{id}/documents/{content_id}/file` (cả fallback `s3://seed/...` và file thật từ MinIO)
    3. `GET /workspaces/{id}/documents/{content_id}/pages/{page_number}/render` (trả về PNG + X-Page-Width/Height/Total-Pages)
    """
    ws_id = uuid.uuid4()
    app_id = uuid.uuid4()
    content_id = uuid.uuid4()
    doc_id = uuid.uuid4()
    now = datetime.now(UTC)

    ws = Workspace(
        workspace_id=ws_id,
        credit_application_id=app_id,
        title="Hồ sơ Thép Hòa Bình",
        status=WorkspaceStatus.READY,
        created_at=now,
    )
    src_doc = SourceDocument(
        doc_id=doc_id,
        application_id=app_id,
        workspace_id=ws_id,
        content_id=content_id,
        doc_title="Báo cáo tài chính 2025.pdf",
        document_type="BCTC",
        source_url="s3://seed/bctc-2025.pdf",
        synced_at=now,
    )
    seed_content = DocumentContent(
        content_id=content_id,
        content_hash="c" * 64,
        mime_type="application/pdf",
        raw_storage_uri="s3://seed/bctc-2025.pdf",
        file_size_bytes=180_000,
        page_count=3,
        status=DocumentProcessingStatus.INDEXED,
    )

    chunks = [
        DocumentChunk(
            chunk_id=uuid.uuid4(),
            content_id=content_id,
            page_number=1,
            paragraph_index=0,
            chunk_text="BÁO CÁO TÀI CHÍNH ĐÃ ĐƯỢC KIỂM TOÁN NĂM 2025 - CÔNG TY CP THÉP HÒA BÌNH",
            bounding_boxes=[
                {
                    "page": 1,
                    "x0": 60.0,
                    "y0": 90.0,
                    "x1": 530.0,
                    "y1": 150.0,
                    "page_width": 595.28,
                    "page_height": 841.89,
                }
            ],
        ),
        DocumentChunk(
            chunk_id=uuid.uuid4(),
            content_id=content_id,
            page_number=2,
            paragraph_index=0,
            chunk_text="Bảng cân đối kế toán: Tổng tài sản 480 tỷ đồng; Vốn chủ sở hữu 150 tỷ đồng.",
            bounding_boxes=[
                {
                    "page": 2,
                    "x0": 55.0,
                    "y0": 180.0,
                    "x1": 540.0,
                    "y1": 260.0,
                    "page_width": 595.28,
                    "page_height": 841.89,
                }
            ],
        ),
    ]

    session = AsyncMock()
    session.execute = AsyncMock(
        return_value=_DummyExecResult(first_row=(src_doc, seed_content))
    )
    session.scalars = AsyncMock(return_value=_DummyScalars(chunks))

    # 1. GET /chunks
    chunks_out = await get_workspace_document_chunks(
        content_id=content_id,
        ws=ws,
        session=session,
    )
    assert chunks_out.content_id == content_id
    assert chunks_out.doc_id == doc_id
    assert chunks_out.source_scope == "WORKSPACE"
    assert chunks_out.page_count == 3
    assert chunks_out.has_physical_file is True
    assert len(chunks_out.chunks) == 2
    assert chunks_out.chunks[1].page_number == 2
    assert chunks_out.chunks[1].bounding_boxes is not None
    assert chunks_out.chunks[1].bounding_boxes[0]["y0"] == 180.0

    # 2. GET /file với dữ liệu seed (`s3://seed/...`) -> Tự động dựng PDF chuẩn A4 hợp lệ
    file_resp = await get_workspace_document_file(
        content_id=content_id,
        ws=ws,
        session=session,
    )
    assert file_resp.media_type == "application/pdf"
    assert file_resp.body.startswith(b"%PDF-")
    assert "inline; filename=" in file_resp.headers["content-disposition"]

    with fitz.open(stream=bytes(file_resp.body), filetype="pdf") as synth_doc:
        assert len(synth_doc) == 3
        assert round(synth_doc[1].rect.width, 2) == 595.28
        assert round(synth_doc[1].rect.height, 2) == 841.89

    # 3. GET /pages/{page_number}/render -> Render trang 2 ra ảnh PNG sắc nét + headers kích thước trang
    render_resp = await render_workspace_document_page(
        content_id=content_id,
        page_number=2,
        dpi=150,
        ws=ws,
        session=session,
    )
    assert render_resp.media_type == "image/png"
    # Magic bytes của PNG: \x89PNG\r\n\x1a\n
    assert render_resp.body.startswith(b"\x89PNG\r\n\x1a\n")
    assert render_resp.headers["x-page-width"] == "595.28"
    assert render_resp.headers["x-page-height"] == "841.89"
    assert render_resp.headers["x-total-pages"] == "3"
    assert render_resp.headers["cache-control"] == "private, max-age=300"

    # 4. Kiểm thử đọc file PDF thật từ MinIO StorageClient khi `raw_storage_uri` là URI MinIO thật
    real_pdf = fitz.open()
    p1 = real_pdf.new_page(width=612.0, height=792.0)  # US Letter
    p1.insert_text((72, 100), "Real PDF from MinIO Storage")
    real_pdf_bytes = real_pdf.tobytes()
    real_pdf.close()

    minio_content = DocumentContent(
        content_id=content_id,
        content_hash="d" * 64,
        mime_type="application/pdf",
        raw_storage_uri="s3://credit-docs/raw/real-minio.pdf",
        file_size_bytes=len(real_pdf_bytes),
        page_count=1,
        status=DocumentProcessingStatus.INDEXED,
    )
    session.execute = AsyncMock(
        return_value=_DummyExecResult(first_row=(src_doc, minio_content))
    )
    fake_storage = AsyncMock()
    fake_storage.get_object = AsyncMock(return_value=real_pdf_bytes)

    svc_with_storage = WorkspaceService(session, storage=fake_storage)
    raw_bytes, mime, fname = await svc_with_storage.get_workspace_document_raw_file(ws, content_id)
    assert raw_bytes == real_pdf_bytes
    assert mime == "application/pdf"
    assert fname.endswith(".pdf")
    fake_storage.get_object.assert_awaited_once_with("s3://credit-docs/raw/real-minio.pdf")

    png_bytes, pw, ph, total = await svc_with_storage.render_workspace_document_page_png(
        ws, content_id, page_number=1, dpi=120
    )
    assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    assert round(pw, 2) == 612.0
    assert round(ph, 2) == 792.0
    assert total == 1
