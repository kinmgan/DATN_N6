"""Integration tests cho phân hệ Kho Tri Thức (/api/v1/knowledge): Categories, Documents, Multi-Version, Retry-Ingest & Active Semantic Search."""

from __future__ import annotations

import uuid
from datetime import date, timedelta

import httpx
import pytest

from app.core.enums import DocumentProcessingStatus, UserRole
from app.core.security import hash_password
from app.modules.identity.models import User
from app.modules.knowledge.models import DocumentContent
from app.modules.knowledge.services.ingestion_service import IngestionService
from app.workers.schemas import IngestDocumentPayload
from tests.fakes import FakeEmbedder, InMemoryStorage

pytestmark = pytest.mark.integration


@pytest.fixture
def fake_storage() -> InMemoryStorage:
    return InMemoryStorage()


@pytest.fixture
def fake_embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def enqueued_jobs() -> list[IngestDocumentPayload]:
    return []


@pytest.fixture
async def client(session, monkeypatch, fake_storage, fake_embedder, enqueued_jobs):
    from app.run_api import create_app

    monkeypatch.setattr("app.modules.knowledge.services.content_service.get_storage", lambda: fake_storage)
    monkeypatch.setattr("app.modules.knowledge.services.ingestion_service.get_storage", lambda: fake_storage)
    monkeypatch.setattr("app.modules.knowledge.services.ingestion_service.get_embedder", lambda: fake_embedder)
    monkeypatch.setattr("app.modules.knowledge.services.knowledge_service.get_embedder", lambda: fake_embedder)

    async def _capture_enqueue(payload, **kwargs):
        enqueued_jobs.append(payload)

    monkeypatch.setattr("app.modules.knowledge.services.content_service.enqueue_job_payload", _capture_enqueue)

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _admin_headers(client: httpx.AsyncClient, session) -> dict[str, str]:
    admin = User(
        username="kb_admin",
        email="kb_admin@bank.vn",
        password_hash=hash_password("AdminPass123"),
        role=UserRole.ADMIN,
        is_active=True,
    )
    session.add(admin)
    await session.commit()
    r = await client.post("/api/v1/auth/login", json={"username": "kb_admin", "password": "AdminPass123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def test_knowledge_categories_crud_and_delete_constraint(client, session):
    """Kiểm thử tạo danh mục, chặn trùng tên không phân biệt hoa/thường, đếm document_count và chặn xóa khi còn tài liệu."""
    headers = await _admin_headers(client, session)

    # 1. Tạo danh mục mới (201 Created)
    r_cat1 = await client.post(
        "/api/v1/knowledge/categories",
        json={"title": "Quy định Tín dụng"},
        headers=headers,
    )
    assert r_cat1.status_code == 201, r_cat1.text
    cat1_id = r_cat1.json()["knowledge_category_id"]

    # Chặn trùng tên không phân biệt hoa/thường -> 409 Conflict
    r_dup = await client.post(
        "/api/v1/knowledge/categories",
        json={"title": "  quy định tín dụng  "},
        headers=headers,
    )
    assert r_dup.status_code == 409

    # Tạo danh mục thứ 2 để chuyển tài liệu
    r_cat2 = await client.post(
        "/api/v1/knowledge/categories",
        json={"title": "Chính sách Tài sản bảo đảm"},
        headers=headers,
    )
    assert r_cat2.status_code == 201
    cat2_id = r_cat2.json()["knowledge_category_id"]

    # 2. Upload 1 tài liệu vào cat1
    r_doc = await client.post(
        "/api/v1/knowledge/documents",
        data={"knowledge_category_id": cat1_id, "title": "Quy chế cho vay KHDN"},
        files={"file": ("quy-che.txt", "Điều 1. Quy định chung về cấp tín dụng.".encode(), "text/plain")},
        headers=headers,
    )
    assert r_doc.status_code == 201, r_doc.text
    doc_id = r_doc.json()["doc_id"]

    # Kiểm tra document_count trên từng danh mục
    r_list = await client.get("/api/v1/knowledge/categories", headers=headers)
    assert r_list.status_code == 200
    counts = {item["knowledge_category_id"]: item["document_count"] for item in r_list.json()["items"]}
    assert counts[cat1_id] == 1
    assert counts[cat2_id] == 0

    # 3. Ràng buộc chống xóa danh mục đang chứa tài liệu -> 409 Conflict
    r_del_blocked = await client.delete(f"/api/v1/knowledge/categories/{cat1_id}", headers=headers)
    assert r_del_blocked.status_code == 409

    # Chuyển tài liệu sang cat2 rồi xóa cat1 -> 204 No Content
    r_move = await client.patch(
        f"/api/v1/knowledge/documents/{doc_id}",
        json={"knowledge_category_id": cat2_id},
        headers=headers,
    )
    assert r_move.status_code == 200

    r_del_ok = await client.delete(f"/api/v1/knowledge/categories/{cat1_id}", headers=headers)
    assert r_del_ok.status_code == 204


async def test_document_upload_sha256_dedupe_and_validations(client, session, monkeypatch):
    """Kiểm thử upload multipart, khử trùng SHA-256, ràng buộc ngày hiệu lực, dung lượng >25MB và MIME không hỗ trợ."""
    headers = await _admin_headers(client, session)
    r_cat = await client.post(
        "/api/v1/knowledge/categories",
        json={"title": "Quy trình Thẩm định"},
        headers=headers,
    )
    cat_id = r_cat.json()["knowledge_category_id"]

    # 1. Ràng buộc expiry_date < effective_date -> 400 Bad Request
    r_bad_dates = await client.post(
        "/api/v1/knowledge/documents",
        data={
            "knowledge_category_id": cat_id,
            "title": "Văn bản sai ngày",
            "effective_date": "2026-06-01",
            "expiry_date": "2026-05-01",
        },
        files={"file": ("a.txt", b"noi dung", "text/plain")},
        headers=headers,
    )
    assert r_bad_dates.status_code in (400, 422)

    # 2. Ràng buộc MIME type không hỗ trợ -> 422 UnsupportedDocumentError
    r_bad_mime = await client.post(
        "/api/v1/knowledge/documents",
        data={"knowledge_category_id": cat_id, "title": "File nén không hỗ trợ"},
        files={"file": ("archive.zip", b"PK\x03\x04fakezip", "application/zip")},
        headers=headers,
    )
    assert r_bad_mime.status_code in (400, 415, 422)

    # 3. Ràng buộc vượt dung lượng tối đa (giả lập giới hạn để kiểm tra nhanh không tốn RAM)
    monkeypatch.setattr(
        "app.modules.knowledge.controllers.knowledge_controller._read_upload_limited",
        lambda file, max_bytes=100: _read_upload_small(file, 100),
    )

    async def _read_upload_small(file, limit):
        from app.modules.knowledge.controllers.knowledge_controller import BadRequestError

        data = await file.read()
        if len(data) > limit:
            raise BadRequestError("Kích thước tệp vượt quá giới hạn 25 MB.")
        return data

    r_too_large = await client.post(
        "/api/v1/knowledge/documents",
        data={"knowledge_category_id": cat_id, "title": "File quá lớn"},
        files={"file": ("big.txt", b"x" * 200, "text/plain")},
        headers=headers,
    )
    assert r_too_large.status_code in (400, 413, 422)

    # 4. Upload 2 văn bản cùng nội dung byte -> tái sử dụng cùng content_id theo SHA-256
    same_bytes = "Điều 1. Hạn mức cấp tín dụng tối đa không vượt quá 15% vốn tự có.".encode()
    r_doc1 = await client.post(
        "/api/v1/knowledge/documents",
        data={"knowledge_category_id": cat_id, "title": "Văn bản 1"},
        files={"file": ("vb1.txt", same_bytes, "text/plain")},
        headers=headers,
    )
    r_doc2 = await client.post(
        "/api/v1/knowledge/documents",
        data={"knowledge_category_id": cat_id, "title": "Văn bản 2 (cùng nội dung)"},
        files={"file": ("vb2.txt", same_bytes, "text/plain")},
        headers=headers,
    )
    assert r_doc1.status_code == 201 and r_doc2.status_code == 201
    cid1 = r_doc1.json()["versions"][0]["content_id"]
    cid2 = r_doc2.json()["versions"][0]["content_id"]
    assert cid1 == cid2


async def test_multi_version_lifecycle_retry_ingest_and_active_semantic_search(
    client, session, fake_storage, fake_embedder, enqueued_jobs
):
    """Kiểm thử quản lý phiên bản v1/v2, chặn xóa phiên bản duy nhất, retry-ingest và tìm kiếm ngữ nghĩa active_only."""
    headers = await _admin_headers(client, session)
    r_cat = await client.post(
        "/api/v1/knowledge/categories",
        json={"title": "Chính sách Tỷ lệ LTV"},
        headers=headers,
    )
    cat_id = r_cat.json()["knowledge_category_id"]

    # 1. Tạo tài liệu v1 (nội dung cũ: Trần LTV tối đa là 80%)
    v1_text = "Điều 1. Trần LTV tối đa áp dụng cho bất động sản là 80% giá trị định giá."
    r_create = await client.post(
        "/api/v1/knowledge/documents",
        data={"knowledge_category_id": cat_id, "title": "Quy định LTV năm 2024 (v1)"},
        files={"file": ("ltv-v1.txt", v1_text.encode("utf-8"), "text/plain")},
        headers=headers,
    )
    assert r_create.status_code == 201, r_create.text
    doc_id = r_create.json()["doc_id"]
    v1_info = r_create.json()["versions"][0]
    v1_id = v1_info["version_id"]
    v1_cid = uuid.UUID(v1_info["content_id"])
    assert v1_info["version_number"] == 1

    # Chặn xóa phiên bản duy nhất когда chỉ có v1 -> 409 Conflict
    r_del_only = await client.delete(f"/api/v1/knowledge/versions/{v1_id}", headers=headers)
    assert r_del_only.status_code == 409

    # Ingest v1 thành INDEXED
    await IngestionService(session, storage=fake_storage, embedder=fake_embedder).ingest(v1_cid)
    await session.commit()

    # 2. Upload phiên bản mới v2 (nội dung mới: Trần LTV tối đa giảm xuống 70%)
    v2_text = "Điều 1. Trần LTV tối đa áp dụng cho bất động sản giảm xuống 70% giá trị định giá."
    today = date.today()
    r_v2 = await client.post(
        f"/api/v1/knowledge/documents/{doc_id}/versions",
        data={
            "title": "Quy định LTV năm 2026 (v2)",
            "effective_date": (today - timedelta(days=10)).isoformat(),
            "expiry_date": (today + timedelta(days=365)).isoformat(),
        },
        files={"file": ("ltv-v2.txt", v2_text.encode("utf-8"), "text/plain")},
        headers=headers,
    )
    assert r_v2.status_code == 201, r_v2.text
    v2_info = r_v2.json()
    v2_id = v2_info["version_id"]
    v2_cid = uuid.UUID(v2_info["content_id"])
    assert v2_info["version_number"] == 2

    # Truy vấn danh sách tài liệu luôn hiển thị phiên bản mới nhất (v2) và version_count = 2
    r_docs = await client.get("/api/v1/knowledge/documents", headers=headers)
    assert r_docs.status_code == 200
    doc_row = next(d for d in r_docs.json()["items"] if d["doc_id"] == doc_id)
    assert doc_row["version_count"] == 2
    assert doc_row["latest_version"]["version_number"] == 2
    assert doc_row["latest_version"]["title"] == "Quy định LTV năm 2026 (v2)"

    # 3. Kiểm thử Retry-Ingest khi v2 gặp lỗi FAILED
    session.expire_all()
    v2_content_db = await session.get(DocumentContent, v2_cid)
    assert v2_content_db is not None
    v2_content_db.status = DocumentProcessingStatus.FAILED
    await session.commit()
    enqueued_jobs.clear()

    r_retry = await client.post(f"/api/v1/knowledge/versions/{v2_id}/retry-ingest", headers=headers)
    assert r_retry.status_code == 200, r_retry.text
    assert r_retry.json()["status"] == "PENDING"
    assert len(enqueued_jobs) == 1
    assert enqueued_jobs[0].content_id == v2_cid and enqueued_jobs[0].force is True

    # Ingest v2 thành công sang INDEXED
    await IngestionService(session, storage=fake_storage, embedder=fake_embedder).ingest(v2_cid)
    await session.commit()

    # 4. Tạo thêm 1 tài liệu khác đã hết hạn (expiry_date < today) và ingest
    expired_text = "Điều 1. Trần LTV tối đa chương trình ưu đãi cũ là 85% đã hết hiệu lực."
    r_expired = await client.post(
        "/api/v1/knowledge/documents",
        data={
            "knowledge_category_id": cat_id,
            "title": "Quy định LTV hết hạn",
            "effective_date": (today - timedelta(days=400)).isoformat(),
            "expiry_date": (today - timedelta(days=1)).isoformat(),
        },
        files={"file": ("ltv-expired.txt", expired_text.encode("utf-8"), "text/plain")},
        headers=headers,
    )
    assert r_expired.status_code == 201
    expired_cid = uuid.UUID(r_expired.json()["versions"][0]["content_id"])
    await IngestionService(session, storage=fake_storage, embedder=fake_embedder).ingest(expired_cid)
    await session.commit()

    # 5. Tìm kiếm ngữ nghĩa với active_only=true -> CHỈ trả về chunk của v2 đang hiệu lực, không trả về v1 hay tài liệu hết hạn
    r_search = await client.get(
        "/api/v1/knowledge/search",
        params={"q": v2_text, "active_only": True, "top_k": 5},
        headers=headers,
    )
    assert r_search.status_code == 200, r_search.text
    hits = r_search.json()["items"]
    assert len(hits) >= 1
    returned_cids = {h["content_id"] for h in hits}
    assert str(v2_cid) in returned_cids
    assert str(v1_cid) not in returned_cids
    assert str(expired_cid) not in returned_cids
    assert any("70%" in h["chunk_text"] for h in hits)

    # 6. Xóa phiên bản cũ v1 khi đã có v2 -> 204 No Content
    r_del_v1 = await client.delete(f"/api/v1/knowledge/versions/{v1_id}", headers=headers)
    assert r_del_v1.status_code == 204
