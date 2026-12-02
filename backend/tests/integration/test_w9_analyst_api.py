"""Integration tests trên PostgreSQL + pgvector thật cho các REST API Chuyên viên Tuần 9.

Bao phủ:
- UC-10: Đổi tên cuộc trò chuyện (`PATCH /threads/{tid}`), validation, chống IDOR & bất biến (`DELETE` -> 405).
- UC-05b & UC-07: Danh sách tài liệu Workspace/Knowledge, tìm kiếm Hybrid Search + cô lập tuyệt đối,
  xem danh sách chunks theo thứ tự `(page_number, paragraph_index)`, tải file PDF gốc & render PNG trang PDF + Anti-IDOR.
- UC-05a & UC-07: Ngữ cảnh LOS, tra cứu trực tiếp CIC/T24, cảnh báo lệch định danh MST/CIF,
  lưu bản ghi kiểm toán `external_query_records`, xem chi tiết bản ghi (ANALYST & AI_AGENT), phân quyền & Anti-IDOR.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

import httpx
import pymupdf as fitz
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import (
    AssignmentStatus,
    DocumentProcessingStatus,
    RunStatus,
    SourceSystemStatus,
    UserRole,
    WorkspaceStatus,
)
from app.core.security import hash_password
from app.modules.conversation.models import ConversationThread
from app.modules.credit.models import Company, CreditApplication
from app.modules.external_query.models import ExternalQueryRecord, ExternalSourceSystem
from app.modules.identity.models import User
from app.modules.investigation.models import InvestigationRun
from app.modules.knowledge.models import (
    DocumentChunk,
    DocumentContent,
    KnowledgeCategory,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
)
from app.modules.workspace.models import SourceDocument, Workspace, WorkspaceAssignment
from tests.fakes import FakeEmbedder, InMemoryStorage

pytestmark = pytest.mark.integration


@dataclass(slots=True)
class _SeededEnv:
    admin: User
    a1: User
    a2: User
    co_1: Company
    co_2: Company
    app_1: CreditApplication
    app_2: CreditApplication
    ws_1: Workspace
    ws_2: Workspace
    cic_system: ExternalSourceSystem
    t24_system: ExternalSourceSystem


@pytest.fixture
async def client(session: AsyncSession):
    from app.run_api import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        yield c


async def _login(client: httpx.AsyncClient, username: str, password: str = "pw") -> dict[str, str]:
    r = await client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def _seed_two_workspaces(session: AsyncSession) -> _SeededEnv:
    admin = User(
        username="adm_w9",
        email="adm_w9@bank.vn",
        password_hash=hash_password("pw"),
        role=UserRole.ADMIN,
    )
    a1 = User(
        username="a1_w9",
        email="a1_w9@bank.vn",
        password_hash=hash_password("pw"),
        role=UserRole.ANALYST,
    )
    a2 = User(
        username="a2_w9",
        email="a2_w9@bank.vn",
        password_hash=hash_password("pw"),
        role=UserRole.ANALYST,
    )

    co_1 = Company(
        company_name="Công ty Cổ phần Thép Hoà Bình",
        tax_code="0101234567",
        cif_code="CIF000001",
        legal_representative="Nguyễn Văn An",
        charter_capital=Decimal("350000000000"),
    )
    co_2 = Company(
        company_name="Công ty TNHH Thực phẩm Sao Mai",
        tax_code="0309876543",
        cif_code="CIF000002",
        legal_representative="Trần Thị Bình",
        charter_capital=Decimal("50000000000"),
    )

    cic_system = ExternalSourceSystem(
        system_name="Trung tâm Thông tin Tín dụng Quốc gia (CIC)",
        system_code="CIC",
        status=SourceSystemStatus.HEALTHY,
    )
    t24_system = ExternalSourceSystem(
        system_name="Core Banking Temenos T24",
        system_code="T24",
        status=SourceSystemStatus.HEALTHY,
    )

    session.add_all([admin, a1, a2, co_1, co_2, cic_system, t24_system])
    await session.flush()

    app_1 = CreditApplication(
        company_id=co_1.company_id,
        requested_amount=Decimal("80000000000"),
        loan_term_months=36,
        facility_type="Hạn mức tín dụng ngắn hạn",
    )
    app_2 = CreditApplication(
        company_id=co_2.company_id,
        requested_amount=Decimal("20000000000"),
        loan_term_months=12,
        facility_type="Vay món",
    )
    session.add_all([app_1, app_2])
    await session.flush()

    ws_1 = Workspace(
        credit_application_id=app_1.application_id,
        title="Hồ sơ thẩm định Thép Hoà Bình",
        status=WorkspaceStatus.READY,
    )
    ws_2 = Workspace(
        credit_application_id=app_2.application_id,
        title="Hồ sơ thẩm định Thực phẩm Sao Mai",
        status=WorkspaceStatus.READY,
    )
    session.add_all([ws_1, ws_2])
    await session.flush()

    session.add_all(
        [
            WorkspaceAssignment(
                workspace_id=ws_1.workspace_id,
                admin_id=admin.user_id,
                analyst_id=a1.user_id,
                status=AssignmentStatus.ASSIGNED,
            ),
            WorkspaceAssignment(
                workspace_id=ws_2.workspace_id,
                admin_id=admin.user_id,
                analyst_id=a2.user_id,
                status=AssignmentStatus.ASSIGNED,
            ),
        ]
    )
    await session.commit()

    return _SeededEnv(
        admin=admin,
        a1=a1,
        a2=a2,
        co_1=co_1,
        co_2=co_2,
        app_1=app_1,
        app_2=app_2,
        ws_1=ws_1,
        ws_2=ws_2,
        cic_system=cic_system,
        t24_system=t24_system,
    )


def _build_two_page_pdf_bytes() -> bytes:
    """Sinh 1 tệp PDF 2 trang hợp lệ trong bộ nhớ bằng PyMuPDF (`fitz`)."""
    doc = fitz.open()
    try:
        p1 = doc.new_page(width=595.28, height=841.89)
        p1.insert_text((50, 100), "BCTC 2025 - Thep Hoa Binh - Trang 1: Von gop thuc te 350 ty dong")
        p2 = doc.new_page(width=595.28, height=841.89)
        p2.insert_text((50, 100), "BCTC 2025 - Thep Hoa Binh - Trang 2: Tong no vay ngan hang 150 ty dong")
        return doc.tobytes()
    finally:
        doc.close()


# ============================================================================
# Bộ Test Case 2.1 — UC-10: Đổi tên cuộc trò chuyện & Tính bất biến (No DELETE)
# ============================================================================


async def test_uc10_rename_thread_and_immutability(client: httpx.AsyncClient, session: AsyncSession):
    env = await _seed_two_workspaces(session)
    h_a1 = await _login(client, env.a1.username)
    h_a2 = await _login(client, env.a2.username)

    ws1_id = env.ws_1.workspace_id
    ws2_id = env.ws_2.workspace_id

    # 1. Tạo thread mới trong ws_1 với tiêu đề mặc định "Cuộc trò chuyện mới"
    r_create = await client.post(
        f"/api/v1/workspaces/{ws1_id}/threads",
        json={"title": "Cuộc trò chuyện mới"},
        headers=h_a1,
    )
    assert r_create.status_code == 201, r_create.text
    created = r_create.json()
    tid = created["thread_id"]
    assert created["title"] == "Cuộc trò chuyện mới"
    old_updated_at = datetime.fromisoformat(created["updated_at"])

    # Đổi tên thành công (kèm khoảng trắng đầu/cuối để kiểm chứng trim)
    r_patch = await client.patch(
        f"/api/v1/workspaces/{ws1_id}/threads/{tid}",
        json={"title": "  Đối chiếu BCTC & CIC Thép Hoà Bình  "},
        headers=h_a1,
    )
    assert r_patch.status_code == 200, r_patch.text
    patched = r_patch.json()
    assert patched["thread_id"] == tid
    assert patched["title"] == "Đối chiếu BCTC & CIC Thép Hoà Bình"

    # Kiểm chứng dữ liệu thật trong PostgreSQL (bao gồm updated_at >= old_updated_at)
    session.expire_all()
    db_thread = await session.get(ConversationThread, uuid.UUID(tid))
    assert db_thread is not None
    assert db_thread.title == "Đối chiếu BCTC & CIC Thép Hoà Bình"
    assert db_thread.updated_at >= old_updated_at

    # 2. Validation dữ liệu đầu vào
    r_empty = await client.patch(
        f"/api/v1/workspaces/{ws1_id}/threads/{tid}",
        json={"title": ""},
        headers=h_a1,
    )
    assert r_empty.status_code == 422

    r_spaces = await client.patch(
        f"/api/v1/workspaces/{ws1_id}/threads/{tid}",
        json={"title": "    "},
        headers=h_a1,
    )
    assert r_spaces.status_code == 400

    # 3. Bảo mật, chống IDOR & bất biến (không hỗ trợ DELETE thread)
    r_ws2_thread = await client.post(
        f"/api/v1/workspaces/{ws2_id}/threads",
        json={"title": "Luồng riêng của Sao Mai"},
        headers=h_a2,
    )
    assert r_ws2_thread.status_code == 201
    thread_ws2_id = r_ws2_thread.json()["thread_id"]

    # a1 dùng ws_1 path để sửa thread thuộc ws_2 -> 404 Not Found
    r_idor = await client.patch(
        f"/api/v1/workspaces/{ws1_id}/threads/{thread_ws2_id}",
        json={"title": "Cố tình sửa chéo"},
        headers=h_a1,
    )
    assert r_idor.status_code == 404

    # a2 (không được phân công ws_1) sửa thread của ws_1 -> 403 Forbidden
    r_forbidden = await client.patch(
        f"/api/v1/workspaces/{ws1_id}/threads/{tid}",
        json={"title": "a2 sửa trái phép"},
        headers=h_a2,
    )
    assert r_forbidden.status_code == 403

    # DELETE /threads/{tid} -> 405 Method Not Allowed (bảo toàn lịch sử thẩm định)
    r_delete = await client.delete(
        f"/api/v1/workspaces/{ws1_id}/threads/{tid}",
        headers=h_a1,
    )
    assert r_delete.status_code == 405


# ============================================================================
# Bộ Test Case 2.2 — UC-05b & UC-07: Tài liệu DMS/KB, Search, Chunks, File & Render PNG
# ============================================================================


async def test_uc05b_uc07_workspace_documents_search_chunks_file_render_and_isolation(
    client: httpx.AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    env = await _seed_two_workspaces(session)
    h_a1 = await _login(client, env.a1.username)
    h_a2 = await _login(client, env.a2.username)

    pdf_bytes = _build_two_page_pdf_bytes()
    storage = InMemoryStorage()
    raw_uri_ws1 = await storage.put_object("raw/bctc_2025.pdf", pdf_bytes, content_type="application/pdf")
    assert raw_uri_ws1 == "s3://test/raw/bctc_2025.pdf"

    embedder = FakeEmbedder()
    monkeypatch.setattr("app.modules.workspace.services.workspace_service.get_storage", lambda: storage)
    monkeypatch.setattr("app.modules.knowledge.services.knowledge_service.get_embedder", lambda: embedder)

    # Seed 4 DocumentContent
    content_ws1 = DocumentContent(
        content_hash=hashlib.sha256(pdf_bytes).hexdigest(),
        mime_type="application/pdf",
        raw_storage_uri=raw_uri_ws1,
        file_size_bytes=len(pdf_bytes),
        page_count=2,
        status=DocumentProcessingStatus.INDEXED,
    )
    content_ws2 = DocumentContent(
        content_hash=hashlib.sha256(b"sao-mai-secret-pdf").hexdigest(),
        mime_type="application/pdf",
        raw_storage_uri="s3://test/raw/sao_mai_secret.pdf",
        file_size_bytes=1024,
        page_count=1,
        status=DocumentProcessingStatus.INDEXED,
    )
    content_kb_active = DocumentContent(
        content_hash=hashlib.sha256(b"kb-active-ltv-70").hexdigest(),
        mime_type="application/pdf",
        raw_storage_uri="s3://seed/kb_ltv_active.pdf",
        file_size_bytes=2048,
        page_count=3,
        status=DocumentProcessingStatus.INDEXED,
    )
    content_kb_inactive = DocumentContent(
        content_hash=hashlib.sha256(b"kb-expired-ltv-85").hexdigest(),
        mime_type="application/pdf",
        raw_storage_uri="s3://seed/kb_ltv_expired.pdf",
        file_size_bytes=2048,
        page_count=3,
        status=DocumentProcessingStatus.INDEXED,
    )
    session.add_all([content_ws1, content_ws2, content_kb_active, content_kb_inactive])
    await session.flush()

    # Liên kết SourceDocument cho ws_1 & ws_2
    src_ws1 = SourceDocument(
        application_id=env.app_1.application_id,
        workspace_id=env.ws_1.workspace_id,
        content_id=content_ws1.content_id,
        doc_title="BCTC Kiểm toán 2025 - Thép Hoà Bình.pdf",
        document_type="BCTC",
        source_url="dms://bctc-thep-hoa-binh-2025.pdf",
    )
    src_ws2 = SourceDocument(
        application_id=env.app_2.application_id,
        workspace_id=env.ws_2.workspace_id,
        content_id=content_ws2.content_id,
        doc_title="Hồ sơ mật Thực phẩm Sao Mai.pdf",
        document_type="BCTC",
        source_url="dms://sao-mai-secret.pdf",
    )

    # Liên kết KnowledgeDocument & KnowledgeDocumentVersion (hiệu lực vs đã hết hiệu lực)
    kb_cat = KnowledgeCategory(title="Chính sách TSBĐ")
    session.add(kb_cat)
    await session.flush()

    kb_doc_active = KnowledgeDocument(knowledge_category_id=kb_cat.knowledge_category_id)
    kb_doc_inactive = KnowledgeDocument(knowledge_category_id=kb_cat.knowledge_category_id)
    session.add_all([kb_doc_active, kb_doc_inactive])
    await session.flush()

    kb_ver_active = KnowledgeDocumentVersion(
        knowledge_document_id=kb_doc_active.doc_id,
        content_id=content_kb_active.content_id,
        version_number=2,
        title="Quy định tỷ lệ LTV TSBĐ 2025.pdf",
        effective_date=date(2025, 1, 1),
        expiry_date=None,
    )
    kb_ver_inactive = KnowledgeDocumentVersion(
        knowledge_document_id=kb_doc_inactive.doc_id,
        content_id=content_kb_inactive.content_id,
        version_number=1,
        title="Quy định tỷ lệ LTV cũ 2020 (hết hiệu lực).pdf",
        effective_date=date(2020, 1, 1),
        expiry_date=date(2020, 12, 31),
    )
    session.add_all([src_ws1, src_ws2, kb_ver_active, kb_ver_inactive])
    await session.flush()

    # Tạo embeddings thật qua FakeEmbedder (1024 chiều, khớp pgvector vector(1024))
    chunk_texts = [
        "Vốn góp thực tế Thép Hoà Bình đạt 350 tỷ đồng",
        "Vốn điều lệ đăng ký của Thép Hoà Bình là 350 tỷ đồng",
        "Bảng cân đối kế toán năm 2025: Tổng nợ vay ngân hàng là 150 tỷ đồng",
        "Bí mật kinh doanh Sao Mai 999 tỷ",
        "Tỷ lệ LTV tối đa bất động sản khu công nghiệp là 70%",
        "Quy định cũ đã hết hiệu lực LTV 85%",
    ]
    vecs = await embedder.embed(chunk_texts)

    bbox_ws1_p1_0 = [
        {"page": 1, "x0": 50.0, "y0": 95.0, "x1": 520.0, "y1": 135.0, "page_width": 595.28, "page_height": 841.89}
    ]
    bbox_ws1_p1_1 = [
        {"page": 1, "x0": 50.0, "y0": 150.0, "x1": 520.0, "y1": 190.0, "page_width": 595.28, "page_height": 841.89}
    ]
    bbox_ws1_p2_0 = [
        {"page": 2, "x0": 50.0, "y0": 95.0, "x1": 520.0, "y1": 140.0, "page_width": 595.28, "page_height": 841.89}
    ]
    bbox_kb_active = [
        {"page": 1, "x0": 60.0, "y0": 120.0, "x1": 510.0, "y1": 165.0, "page_width": 595.28, "page_height": 841.89}
    ]

    # Cố tình chèn các chunk của content_ws1 không theo thứ tự trang/đoạn để kiểm chứng ORDER BY
    chunk_ws1_p2_0 = DocumentChunk(
        content_id=content_ws1.content_id,
        chunk_text=chunk_texts[2],
        page_number=2,
        paragraph_index=0,
        bounding_boxes=bbox_ws1_p2_0,
        embedding=vecs[2],
        embedding_model=embedder.model_name,
        embedding_dim=embedder.dim,
    )
    chunk_ws1_p1_1 = DocumentChunk(
        content_id=content_ws1.content_id,
        chunk_text=chunk_texts[1],
        page_number=1,
        paragraph_index=1,
        bounding_boxes=bbox_ws1_p1_1,
        embedding=vecs[1],
        embedding_model=embedder.model_name,
        embedding_dim=embedder.dim,
    )
    chunk_ws1_p1_0 = DocumentChunk(
        content_id=content_ws1.content_id,
        chunk_text=chunk_texts[0],
        page_number=1,
        paragraph_index=0,
        bounding_boxes=bbox_ws1_p1_0,
        embedding=vecs[0],
        embedding_model=embedder.model_name,
        embedding_dim=embedder.dim,
    )
    chunk_ws2 = DocumentChunk(
        content_id=content_ws2.content_id,
        chunk_text=chunk_texts[3],
        page_number=1,
        paragraph_index=0,
        embedding=vecs[3],
        embedding_model=embedder.model_name,
        embedding_dim=embedder.dim,
    )
    chunk_kb_active = DocumentChunk(
        content_id=content_kb_active.content_id,
        chunk_text=chunk_texts[4],
        page_number=1,
        paragraph_index=0,
        bounding_boxes=bbox_kb_active,
        embedding=vecs[4],
        embedding_model=embedder.model_name,
        embedding_dim=embedder.dim,
    )
    chunk_kb_inactive = DocumentChunk(
        content_id=content_kb_inactive.content_id,
        chunk_text=chunk_texts[5],
        page_number=1,
        paragraph_index=0,
        embedding=vecs[5],
        embedding_model=embedder.model_name,
        embedding_dim=embedder.dim,
    )
    session.add_all(
        [
            chunk_ws1_p2_0,
            chunk_ws1_p1_1,
            chunk_ws1_p1_0,
            chunk_ws2,
            chunk_kb_active,
            chunk_kb_inactive,
        ]
    )
    await session.commit()

    ws1_id = env.ws_1.workspace_id
    base_url = f"/api/v1/workspaces/{ws1_id}/documents"

    # 1. GET /documents -> chỉ chứa content_ws1 (WORKSPACE) và content_kb_active (KNOWLEDGE)
    r_list = await client.get(base_url, headers=h_a1)
    assert r_list.status_code == 200, r_list.text
    list_data = r_list.json()
    ws_doc_cids = {d["content_id"] for d in list_data["workspace_documents"]}
    kb_doc_cids = {d["content_id"] for d in list_data["knowledge_documents"]}

    assert ws_doc_cids == {str(content_ws1.content_id)}
    assert all(d["source_scope"] == "WORKSPACE" for d in list_data["workspace_documents"])
    assert kb_doc_cids == {str(content_kb_active.content_id)}
    assert all(d["source_scope"] == "KNOWLEDGE" for d in list_data["knowledge_documents"])
    assert str(content_ws2.content_id) not in (ws_doc_cids | kb_doc_cids)
    assert str(content_kb_inactive.content_id) not in (ws_doc_cids | kb_doc_cids)

    # 2. GET /documents/search?q=vốn góp thực tế&scope=all -> trả về chunk của content_ws1
    r_search_ws1 = await client.get(
        f"{base_url}/search",
        params={"q": "vốn góp thực tế", "scope": "all"},
        headers=h_a1,
    )
    assert r_search_ws1.status_code == 200, r_search_ws1.text
    search_ws1_data = r_search_ws1.json()
    assert search_ws1_data["total_found"] >= 1
    hit_cids_1 = {h["content_id"] for h in search_ws1_data["results"]}
    assert str(content_ws1.content_id) in hit_cids_1
    assert any("350 tỷ đồng" in h["chunk_text"] for h in search_ws1_data["results"])
    assert str(content_ws2.content_id) not in hit_cids_1
    assert str(content_kb_inactive.content_id) not in hit_cids_1

    # 3. GET /documents/search?q=LTV&scope=knowledge -> chỉ trả về chunk của content_kb_active
    r_search_kb = await client.get(
        f"{base_url}/search",
        params={"q": "LTV", "scope": "knowledge"},
        headers=h_a1,
    )
    assert r_search_kb.status_code == 200, r_search_kb.text
    search_kb_data = r_search_kb.json()
    assert search_kb_data["total_found"] == 1
    assert search_kb_data["results"][0]["content_id"] == str(content_kb_active.content_id)
    assert search_kb_data["results"][0]["source_scope"] == "KNOWLEDGE"
    assert "70%" in search_kb_data["results"][0]["chunk_text"]

    # 4. GET /documents/search?q=Bí mật kinh doanh Sao Mai&scope=all -> rỗng [] (cô lập tuyệt đối)
    r_search_isolated = await client.get(
        f"{base_url}/search",
        params={"q": "Bí mật kinh doanh Sao Mai", "scope": "all"},
        headers=h_a1,
    )
    assert r_search_isolated.status_code == 200, r_search_isolated.text
    isolated_data = r_search_isolated.json()
    assert isolated_data["total_found"] == 0
    assert isolated_data["results"] == []

    # 5. GET /documents/{content_ws1}/chunks & /{content_kb_active}/chunks
    r_chunks_ws1 = await client.get(f"{base_url}/{content_ws1.content_id}/chunks", headers=h_a1)
    assert r_chunks_ws1.status_code == 200, r_chunks_ws1.text
    chunks_ws1_data = r_chunks_ws1.json()
    assert chunks_ws1_data["source_scope"] == "WORKSPACE"
    assert chunks_ws1_data["page_count"] == 2
    assert [(c["page_number"], c["paragraph_index"]) for c in chunks_ws1_data["chunks"]] == [
        (1, 0),
        (1, 1),
        (2, 0),
    ]
    assert chunks_ws1_data["chunks"][0]["bounding_boxes"] == bbox_ws1_p1_0
    assert chunks_ws1_data["chunks"][2]["bounding_boxes"] == bbox_ws1_p2_0

    r_chunks_kb = await client.get(f"{base_url}/{content_kb_active.content_id}/chunks", headers=h_a1)
    assert r_chunks_kb.status_code == 200, r_chunks_kb.text
    chunks_kb_data = r_chunks_kb.json()
    assert chunks_kb_data["source_scope"] == "KNOWLEDGE"
    assert len(chunks_kb_data["chunks"]) == 1
    assert chunks_kb_data["chunks"][0]["bounding_boxes"] == bbox_kb_active

    # 6. GET /documents/{content_ws1}/file -> PDF thật từ InMemoryStorage
    r_file = await client.get(f"{base_url}/{content_ws1.content_id}/file", headers=h_a1)
    assert r_file.status_code == 200, r_file.text
    assert r_file.headers["content-type"].startswith("application/pdf")
    assert r_file.content.startswith(b"%PDF")
    assert r_file.content == pdf_bytes

    # 7. GET /documents/{content_ws1}/pages/1/render -> ảnh PNG thật + metadata trang
    r_render = await client.get(f"{base_url}/{content_ws1.content_id}/pages/1/render", headers=h_a1)
    assert r_render.status_code == 200, r_render.text
    assert r_render.headers["content-type"] == "image/png"
    assert r_render.content.startswith(b"\x89PNG\r\n\x1a\n")
    assert r_render.headers["x-total-pages"] == "2"
    assert r_render.headers["x-page-width"] == "595.28"
    assert r_render.headers["x-page-height"] == "841.89"

    # 8. Chốt chặn Bảo mật & Anti-IDOR
    # 8a. a1 truy cập content_ws2 (của ws_2) và content_kb_inactive (hết hiệu lực) dưới ws_1 -> 403
    for forbidden_cid in (content_ws2.content_id, content_kb_inactive.content_id):
        assert (await client.get(f"{base_url}/{forbidden_cid}/chunks", headers=h_a1)).status_code == 403
        assert (await client.get(f"{base_url}/{forbidden_cid}/file", headers=h_a1)).status_code == 403
        assert (await client.get(f"{base_url}/{forbidden_cid}/pages/1/render", headers=h_a1)).status_code == 403

    # 8b. a2 (không được phân công ws_1) gọi mọi endpoint tài liệu của ws_1 -> 403
    assert (await client.get(base_url, headers=h_a2)).status_code == 403
    assert (
        await client.get(f"{base_url}/search", params={"q": "vốn góp"}, headers=h_a2)
    ).status_code == 403
    assert (await client.get(f"{base_url}/{content_ws1.content_id}/chunks", headers=h_a2)).status_code == 403
    assert (await client.get(f"{base_url}/{content_ws1.content_id}/file", headers=h_a2)).status_code == 403
    assert (
        await client.get(f"{base_url}/{content_ws1.content_id}/pages/1/render", headers=h_a2)
    ).status_code == 403


# ============================================================================
# Bộ Test Case 2.3 — UC-05a & UC-07: Tra cứu Trực tiếp CIC / T24, Audit DB & Anti-IDOR
# ============================================================================


async def test_uc05a_uc07_direct_external_queries_cic_t24_audit_and_idor(
    client: httpx.AsyncClient,
    session: AsyncSession,
):
    env = await _seed_two_workspaces(session)
    a1_id = env.a1.user_id
    a2_id = env.a2.user_id
    ws1_id = env.ws_1.workspace_id
    ws2_id = env.ws_2.workspace_id
    cic_sys_id = env.cic_system.external_source_system_id
    t24_sys_id = env.t24_system.external_source_system_id

    h_a1 = await _login(client, env.a1.username)
    h_a2 = await _login(client, env.a2.username)
    h_adm = await _login(client, env.admin.username)

    base_url = f"/api/v1/workspaces/{ws1_id}/external-queries"

    # 1. GET /external-queries/context -> trả về đúng thông tin định danh LOS của ws_1
    r_ctx = await client.get(f"{base_url}/context", headers=h_a1)
    assert r_ctx.status_code == 200, r_ctx.text
    ctx_data = r_ctx.json()
    assert ctx_data["workspace_id"] == str(ws1_id)
    assert ctx_data["company_name"] == "Công ty Cổ phần Thép Hoà Bình"
    assert ctx_data["tax_code"] == "0101234567"
    assert ctx_data["cif_code"] == "CIF000001"
    assert Decimal(str(ctx_data["requested_amount"])) == Decimal("80000000000")

    # 2. POST /cic — Khớp MST (tax_code=None lấy mặc định từ LOS)
    r_cic_match = await client.post(f"{base_url}/cic", json={"tax_code": None}, headers=h_a1)
    assert r_cic_match.status_code == 200, r_cic_match.text
    cic_match = r_cic_match.json()
    assert cic_match["system_code"] == "CIC"
    assert cic_match["lookup_key"] == "0101234567"
    assert cic_match["response_status"] == "SUCCESS"
    assert cic_match["identity_mismatch_warning"] is False
    assert cic_match["warning_message"] is None
    assert cic_match["report"]["credit_score"] == 720
    cic_match_record_id = uuid.UUID(cic_match["record_id"])

    # Kiểm chứng trực tiếp bản ghi kiểm toán trong PostgreSQL
    session.expire_all()
    db_cic_1 = await session.get(ExternalQueryRecord, cic_match_record_id)
    assert db_cic_1 is not None
    assert db_cic_1.workspace_id == ws1_id
    assert db_cic_1.user_id == a1_id
    assert db_cic_1.run_id is None
    assert db_cic_1.lookup_key == "0101234567"
    assert db_cic_1.response_status == "SUCCESS"
    assert db_cic_1.response_result["credit_score"] == 720
    assert db_cic_1.response_result["risk_group"] == "1"

    # 3. POST /cic — Lệch MST (0309876543 của Sao Mai) -> bật cảnh báo nhưng vẫn ghi audit log
    r_cic_mismatch = await client.post(f"{base_url}/cic", json={"tax_code": "0309876543"}, headers=h_a1)
    assert r_cic_mismatch.status_code == 200, r_cic_mismatch.text
    cic_mismatch = r_cic_mismatch.json()
    assert cic_mismatch["lookup_key"] == "0309876543"
    assert cic_mismatch["identity_mismatch_warning"] is True
    assert cic_mismatch["warning_message"] is not None
    assert "0309876543" in cic_mismatch["warning_message"]
    assert "0101234567" in cic_mismatch["warning_message"]

    db_cic_2 = await session.get(ExternalQueryRecord, uuid.UUID(cic_mismatch["record_id"]))
    assert db_cic_2 is not None
    assert db_cic_2.workspace_id == ws1_id
    assert db_cic_2.user_id == a1_id
    assert db_cic_2.run_id is None
    assert db_cic_2.lookup_key == "0309876543"
    assert db_cic_2.response_result["identity_mismatch_warning"] is True

    # 4. POST /t24 — Hợp lệ + lọc khoảng ngày 2025 + lệch CIF + sai khoảng ngày
    r_t24_ok = await client.post(
        f"{base_url}/t24",
        json={"cif_code": None, "start_date": "2025-01-01", "end_date": "2025-12-31"},
        headers=h_a1,
    )
    assert r_t24_ok.status_code == 200, r_t24_ok.text
    t24_ok = r_t24_ok.json()
    assert t24_ok["system_code"] == "T24"
    assert t24_ok["lookup_key"] == "CIF000001"
    assert t24_ok["identity_mismatch_warning"] is False
    assert t24_ok["warning_message"] is None
    assert Decimal(t24_ok["summary"]["total_balance"]) == Decimal("12500000000.00")
    assert Decimal(t24_ok["summary"]["credit_turnover_12m"]) == Decimal("130000000000.00")
    assert t24_ok["summary"]["transaction_count"] == 4

    db_t24_1 = await session.get(ExternalQueryRecord, uuid.UUID(t24_ok["record_id"]))
    assert db_t24_1 is not None
    assert db_t24_1.workspace_id == ws1_id
    assert db_t24_1.user_id == a1_id
    assert db_t24_1.run_id is None
    assert db_t24_1.lookup_key == "CIF000001"
    # Snapshot full: khoảng ngày chỉ lọc in-memory, không lưu vào bản ghi
    assert db_t24_1.start_date is None
    assert db_t24_1.end_date is None

    # Lệch CIF -> 200 OK kèm identity_mismatch_warning=True
    r_t24_mismatch = await client.post(
        f"{base_url}/t24",
        json={"cif_code": "CIF000002"},
        headers=h_a1,
    )
    assert r_t24_mismatch.status_code == 200, r_t24_mismatch.text
    t24_mismatch = r_t24_mismatch.json()
    assert t24_mismatch["lookup_key"] == "CIF000002"
    assert t24_mismatch["identity_mismatch_warning"] is True
    assert t24_mismatch["warning_message"] is not None
    assert "CIF000002" in t24_mismatch["warning_message"]

    count_before_bad_date = int(
        await session.scalar(select(func.count()).select_from(ExternalQueryRecord)) or 0
    )

    # Sai khoảng ngày (end_date < start_date) -> 400 Bad Request, không chèn dòng lỗi vào DB
    r_t24_bad_date = await client.post(
        f"{base_url}/t24",
        json={"start_date": "2025-12-31", "end_date": "2025-01-01"},
        headers=h_a1,
    )
    assert r_t24_bad_date.status_code == 400
    count_after_bad_date = int(
        await session.scalar(select(func.count()).select_from(ExternalQueryRecord)) or 0
    )
    assert count_after_bad_date == count_before_bad_date

    # 5. GET /external-queries/{record_id} (UC-07): đọc bản ghi ANALYST, AI_AGENT & chống IDOR
    # 5a. Bản ghi do chuyên viên tạo (user_id != None, run_id == None)
    r_detail_analyst = await client.get(f"{base_url}/{cic_match_record_id}", headers=h_a1)
    assert r_detail_analyst.status_code == 200, r_detail_analyst.text
    detail_analyst = r_detail_analyst.json()
    assert detail_analyst["record_id"] == str(cic_match_record_id)
    assert detail_analyst["system_code"] == "CIC"
    assert detail_analyst["initiated_by"] == "ANALYST"
    assert detail_analyst["user_id"] == str(a1_id)
    assert detail_analyst["run_id"] is None
    assert detail_analyst["response_result"]["credit_score"] == 720

    # 5b. Bản ghi do AI Agent tạo (user_id == None, run_id != None) thuộc ws_1
    agent_run = InvestigationRun(status=RunStatus.COMPLETED, iteration_steps=2)
    session.add(agent_run)
    await session.flush()

    agent_record = ExternalQueryRecord(
        workspace_id=ws1_id,
        external_source_system_id=t24_sys_id,
        user_id=None,
        run_id=agent_run.run_id,
        lookup_key="CIF000001",
        response_status="SUCCESS",
        response_result={"cif_code": "CIF000001", "summary": {"account_count": 1}},
    )
    foreign_ws2_record = ExternalQueryRecord(
        workspace_id=ws2_id,
        external_source_system_id=cic_sys_id,
        user_id=a2_id,
        run_id=None,
        lookup_key="0309876543",
        response_status="SUCCESS",
        response_result={"tax_code": "0309876543", "credit_score": 610},
    )
    session.add_all([agent_record, foreign_ws2_record])
    await session.commit()

    r_detail_agent = await client.get(f"{base_url}/{agent_record.record_id}", headers=h_a1)
    assert r_detail_agent.status_code == 200, r_detail_agent.text
    detail_agent = r_detail_agent.json()
    assert detail_agent["record_id"] == str(agent_record.record_id)
    assert detail_agent["system_code"] == "T24"
    assert detail_agent["initiated_by"] == "AI_AGENT"
    assert detail_agent["user_id"] is None
    assert detail_agent["run_id"] == str(agent_run.run_id)

    # 5c. Chống IDOR: record thuộc ws_2 -> 403 Forbidden; record_id không tồn tại -> 404 Not Found
    r_idor_ws2 = await client.get(f"{base_url}/{foreign_ws2_record.record_id}", headers=h_a1)
    assert r_idor_ws2.status_code == 403

    r_not_found = await client.get(f"{base_url}/{uuid.uuid4()}", headers=h_a1)
    assert r_not_found.status_code == 404

    # 6. Phân quyền (require_workspace_access & require_analyst)
    assert (await client.get(f"{base_url}/context", headers=h_a2)).status_code == 403
    assert (await client.post(f"{base_url}/cic", json={}, headers=h_a2)).status_code == 403
    assert (await client.post(f"{base_url}/t24", json={}, headers=h_a2)).status_code == 403
    assert (await client.get(f"{base_url}/{cic_match_record_id}", headers=h_a2)).status_code == 403

    assert (await client.post(f"{base_url}/cic", json={}, headers=h_adm)).status_code == 403
    assert (await client.post(f"{base_url}/t24", json={}, headers=h_adm)).status_code == 403
