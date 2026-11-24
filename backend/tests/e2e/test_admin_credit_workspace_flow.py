"""Backend API E2E Test: Vòng đời Hồ sơ Xuyên Phân hệ (Admin <-> Worker <-> Analyst)."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy import select

from app.core.enums import ApplicationStatus, DocumentProcessingStatus, UserRole, WorkspaceStatus
from app.core.security import hash_password
from app.modules.credit.models import CreditApplication
from app.modules.identity.models import User
from app.modules.knowledge.models import DocumentChunk
from app.modules.workspace.models import SourceDocument, Workspace
from app.workers.schemas import IngestDocumentPayload, SyncDmsPayload
from app.workers.tasks.ingest_document import ingest_document
from app.workers.tasks.sync_dms import sync_dms
from tests.fakes import FakeEmbedder, InMemoryStorage

pytestmark = pytest.mark.e2e


@pytest.fixture
def fake_storage() -> InMemoryStorage:
    return InMemoryStorage()


@pytest.fixture
def fake_embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def queued_payloads() -> list:
    return []


@pytest.fixture
async def client(session, monkeypatch, fake_storage, fake_embedder, queued_payloads):
    from app.run_api import create_app

    # Thay thế Storage và Embedder bằng InMemoryStorage + FakeEmbedder xuyên suốt API & Worker
    monkeypatch.setattr("app.modules.knowledge.services.content_service.get_storage", lambda: fake_storage)
    monkeypatch.setattr("app.modules.knowledge.services.ingestion_service.get_storage", lambda: fake_storage)
    monkeypatch.setattr("app.modules.knowledge.services.ingestion_service.get_embedder", lambda: fake_embedder)

    # Giả lập các hàm Redis state/pub-sub để không phụ thuộc Redis daemon khi chạy E2E
    for target in (
        "app.modules.credit.services.credit_service.get_document_errors",
    ):
        monkeypatch.setattr(target, AsyncMock(return_value={}))
    for target in (
        "app.modules.credit.services.credit_service.get_workspace_sync_state",
    ):
        monkeypatch.setattr(target, AsyncMock(return_value=None))
    for target in (
        "app.modules.workspace.services.workspace_service.set_workspace_sync_state",
        "app.modules.workspace.services.workspace_service.publish_workspace_event",
        "app.modules.workspace.services.workspace_service.clear_document_error",
        "app.workers.tasks.sync_dms.set_workspace_sync_state",
        "app.workers.tasks.sync_dms.publish_workspace_event",
        "app.workers.tasks.sync_dms.clear_document_error",
        "app.workers.tasks.sync_dms.set_document_error",
        "app.workers.tasks.ingest_document._set_heartbeat",
        "app.workers.tasks.ingest_document._clear_heartbeat",
        "app.workers.tasks.ingest_document.clear_document_error",
        "app.workers.tasks.ingest_document.set_document_error",
        "app.workers.tasks.ingest_document.set_workspace_sync_state",
        "app.workers.tasks.ingest_document.publish_workspace_event",
    ):
        monkeypatch.setattr(target, AsyncMock())

    async def _capture_enqueue(payload, **kwargs):
        queued_payloads.append(payload)

    monkeypatch.setattr("app.modules.workspace.services.workspace_service.enqueue_job_payload", _capture_enqueue)
    monkeypatch.setattr("app.workers.tasks.sync_dms.enqueue_job_payload", _capture_enqueue)

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _login(client: httpx.AsyncClient, username: str, password: str = "Pass123456") -> dict[str, str]:
    r = await client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def test_e2e_credit_application_to_workspace_lifecycle(client, session, queued_payloads):
    """Kịch bản E2E nối thông:
    Bước 1: Admin đồng bộ LOS & tiếp nhận hồ sơ phân công cho analyst_1 -> IN_PROCESSING, Workspace CREATED.
    Bước 2: Worker chạy sync_dms & ingest_document -> sinh DocumentChunk, chuyển Workspace sang READY.
    Bước 3: analyst_1 truy cập Workspace thành công; analyst_2 bị chặn 403 Forbidden.
    Bước 4: Admin đóng hồ sơ (/close) -> cả Application & Workspace sang CLOSED -> analyst_1 lập tức bị chặn 403.
    """
    admin = User(
        username="e2e_admin",
        email="e2e_admin@bank.vn",
        password_hash=hash_password("Pass123456"),
        role=UserRole.ADMIN,
        is_active=True,
    )
    analyst_1 = User(
        username="e2e_analyst_1",
        email="analyst1@bank.vn",
        password_hash=hash_password("Pass123456"),
        role=UserRole.ANALYST,
        is_active=True,
    )
    analyst_2 = User(
        username="e2e_analyst_2",
        email="analyst2@bank.vn",
        password_hash=hash_password("Pass123456"),
        role=UserRole.ANALYST,
        is_active=True,
    )
    session.add_all([admin, analyst_1, analyst_2])
    await session.commit()

    # ── Bước 1: Admin đăng nhập, đồng bộ hồ sơ từ LOS & tiếp nhận phân công cho analyst_1 ──
    h_admin = await _login(client, "e2e_admin")
    r_sync_los = await client.post("/api/v1/credit/applications/sync-los", headers=h_admin)
    assert r_sync_los.status_code == 200, r_sync_los.text
    assert r_sync_los.json()["synced"] >= 1

    r_apps = await client.get("/api/v1/credit/applications", headers=h_admin)
    assert r_apps.status_code == 200
    apps = r_apps.json()["items"]
    assert len(apps) >= 1
    app_id = uuid.UUID(apps[0]["application_id"])

    r_process = await client.post(
        f"/api/v1/credit/applications/{app_id}/process",
        json={"analyst_id": str(analyst_1.user_id)},
        headers=h_admin,
    )
    assert r_process.status_code == 200, r_process.text
    proc_out = r_process.json()
    ws_id = uuid.UUID(proc_out["workspace_id"])
    assert proc_out["application_status"] == ApplicationStatus.IN_PROCESSING.value
    assert proc_out["workspace_status"] == WorkspaceStatus.CREATED.value
    assert proc_out["assigned_analyst_id"] == str(analyst_1.user_id)

    # Trong khi Workspace còn CREATED, analyst_1 chưa thể vào thẩm định (403 Forbidden)
    h_analyst_1 = await _login(client, "e2e_analyst_1")
    h_analyst_2 = await _login(client, "e2e_analyst_2")
    assert (await client.get(f"/api/v1/workspaces/{ws_id}", headers=h_analyst_1)).status_code == 403

    # ── Bước 2: Worker chạy sync_dms và ingest_document chuyển Workspace sang READY ────────
    sync_jobs = [p for p in queued_payloads if isinstance(p, SyncDmsPayload)]
    assert len(sync_jobs) == 1
    queued_payloads.clear()

    await sync_dms({}, sync_jobs[0].to_transport_dict())

    ingest_jobs = [p for p in queued_payloads if isinstance(p, IngestDocumentPayload)]
    assert len(ingest_jobs) >= 1

    for job in ingest_jobs:
        chunks_created = await ingest_document({"job_try": 1}, job.to_transport_dict())
        assert chunks_created >= 1

    # Kiểm chứng toàn bộ SourceDocument đã gắn content_id, sinh DocumentChunk và Workspace chuyển sang READY
    session.expire_all()
    source_docs = list(
        (await session.scalars(select(SourceDocument).where(SourceDocument.workspace_id == ws_id))).all()
    )
    assert len(source_docs) >= 1
    assert all(d.content_id is not None for d in source_docs)

    cids = [d.content_id for d in source_docs if d.content_id is not None]
    chunks = list(
        (await session.scalars(select(DocumentChunk).where(DocumentChunk.content_id.in_(cids)))).all()
    )
    assert len(chunks) >= len(cids)

    ws_db = await session.get(Workspace, ws_id)
    assert ws_db is not None and ws_db.status == WorkspaceStatus.READY

    # Admin gọi lại GET chi tiết hồ sơ thấy workspace_status == READY và indexed_documents == total_documents > 0
    r_detail = await client.get(f"/api/v1/credit/applications/{app_id}", headers=h_admin)
    assert r_detail.status_code == 200
    detail = r_detail.json()
    assert detail["workspace_status"] == WorkspaceStatus.READY.value
    assert detail["total_documents"] > 0
    assert detail["indexed_documents"] == detail["total_documents"]
    assert all(d["status"] == DocumentProcessingStatus.INDEXED.value for d in detail["documents"])

    # ── Bước 3: Chuyên viên được phân công truy cập Workspace ──────────────────────────────
    r_my_ws = await client.get("/api/v1/workspaces", headers=h_analyst_1)
    assert r_my_ws.status_code == 200
    assert [w["workspace_id"] for w in r_my_ws.json()] == [str(ws_id)]

    r_get_ws1 = await client.get(f"/api/v1/workspaces/{ws_id}", headers=h_analyst_1)
    assert r_get_ws1.status_code == 200
    assert r_get_ws1.json()["status"] == WorkspaceStatus.READY.value

    # analyst_2 không được phân công -> bị chặn 403 Forbidden
    r_get_ws2 = await client.get(f"/api/v1/workspaces/{ws_id}", headers=h_analyst_2)
    assert r_get_ws2.status_code == 403

    # ── Bước 4: Admin đóng hồ sơ -> Khóa ngay quyền truy cập của Chuyên viên (NFR-002) ─────
    r_close = await client.post(
        f"/api/v1/credit/applications/{app_id}/close",
        json={"reason": "Hoàn tất phê duyệt tín dụng"},
        headers=h_admin,
    )
    assert r_close.status_code == 200, r_close.text
    assert r_close.json()["status"] == ApplicationStatus.CLOSED.value
    assert r_close.json()["workspace_status"] == WorkspaceStatus.CLOSED.value

    session.expire_all()
    app_db = await session.get(CreditApplication, app_id)
    ws_db_after = await session.get(Workspace, ws_id)
    assert app_db is not None and app_db.status == ApplicationStatus.CLOSED
    assert ws_db_after is not None and ws_db_after.status == WorkspaceStatus.CLOSED

    # Ngay lập tức analyst_1 truy cập lại Workspace hoặc tạo thread hỏi đáp bị từ chối với 403 Forbidden
    assert (await client.get(f"/api/v1/workspaces/{ws_id}", headers=h_analyst_1)).status_code == 403
    assert (
        await client.post(
            f"/api/v1/workspaces/{ws_id}/threads",
            json={"initial_query": "Truy cập sau khi hồ sơ đã đóng"},
            headers=h_analyst_1,
        )
    ).status_code == 403
