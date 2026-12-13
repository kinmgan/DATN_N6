"""Integration tests cho Quản trị Người dùng (/api/v1/admin/users) và Vòng đời Hồ sơ Tín dụng (/api/v1/credit/applications)."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy import select

from app.core.enums import (
    ApplicationStatus,
    AssignmentStatus,
    DocumentProcessingStatus,
    UserRole,
    WorkspaceStatus,
)
from app.core.security import hash_password, verify_password
from app.modules.credit.models import Company, CreditApplication
from app.modules.identity.models import User
from app.modules.knowledge.models import DocumentContent
from app.modules.workspace.models import SourceDocument, Workspace, WorkspaceAssignment
from app.workers.schemas import IngestDocumentPayload, SyncDmsPayload

pytestmark = pytest.mark.integration


@pytest.fixture
async def client(session, monkeypatch):
    from app.run_api import create_app

    # Tránh phụ thuộc kết nối Redis thật khi chạy integration test với Postgres
    monkeypatch.setattr("app.modules.credit.services.credit_service.get_document_errors", AsyncMock(return_value={}))
    monkeypatch.setattr(
        "app.modules.credit.services.credit_service.get_workspace_sync_state", AsyncMock(return_value=None)
    )
    monkeypatch.setattr("app.modules.workspace.services.workspace_service.set_workspace_sync_state", AsyncMock())
    monkeypatch.setattr("app.modules.workspace.services.workspace_service.publish_workspace_event", AsyncMock())
    monkeypatch.setattr("app.modules.workspace.services.workspace_service.clear_document_error", AsyncMock())

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _seed_users(session) -> tuple[User, User, User]:
    admin = User(
        username="admin_root",
        email="admin@bank.vn",
        password_hash=hash_password("AdminPass123"),
        role=UserRole.ADMIN,
        is_active=True,
    )
    analyst1 = User(
        username="analyst_01",
        email="analyst01@bank.vn",
        password_hash=hash_password("AnalystPass123"),
        role=UserRole.ANALYST,
        is_active=True,
    )
    analyst2 = User(
        username="analyst_02",
        email="analyst02@bank.vn",
        password_hash=hash_password("AnalystPass123"),
        role=UserRole.ANALYST,
        is_active=True,
    )
    session.add_all([admin, analyst1, analyst2])
    await session.commit()
    return admin, analyst1, analyst2


async def _login(client: httpx.AsyncClient, username: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def test_users_crud_and_admin_authorization(client, session):
    """Kiểm thử phân quyền require_admin, tạo tài khoản (bcrypt + chống trùng), lọc, khóa và reset mật khẩu."""
    _admin, analyst1, _analyst2 = await _seed_users(session)
    h_admin = await _login(client, "admin_root", "AdminPass123")
    h_analyst = await _login(client, "analyst_01", "AnalystPass123")

    # 1. Chốt chặn phân quyền: ANALYST gọi bất kỳ API quản trị người dùng nào đều bị chặn 403 Forbidden
    assert (await client.get("/api/v1/admin/users", headers=h_analyst)).status_code == 403
    assert (
        await client.post(
            "/api/v1/admin/users",
            json={
                "username": "new_user",
                "email": "new@bank.vn",
                "password": "Password123",
                "role": "ANALYST",
            },
            headers=h_analyst,
        )
    ).status_code == 403
    assert (
        await client.patch(
            f"/api/v1/admin/users/{analyst1.user_id}",
            json={"is_active": False},
            headers=h_analyst,
        )
    ).status_code == 403
    assert (await client.delete(f"/api/v1/admin/users/{analyst1.user_id}", headers=h_analyst)).status_code == 403

    # 2. Tạo tài khoản mới (201 Created) & băm mật khẩu bcrypt, chống trùng username/email (409 Conflict)
    r_create = await client.post(
        "/api/v1/admin/users",
        json={
            "username": "analyst_03",
            "email": "analyst03@bank.vn",
            "password": "StrongPassword123",
            "role": "ANALYST",
        },
        headers=h_admin,
    )
    assert r_create.status_code == 201, r_create.text
    created_data = r_create.json()
    new_uid = uuid.UUID(created_data["user_id"])
    assert created_data["username"] == "analyst_03"
    assert created_data["role"] == "ANALYST"
    assert "password" not in created_data and "password_hash" not in created_data

    session.expire_all()
    db_user = await session.get(User, new_uid)
    assert db_user is not None
    assert db_user.password_hash != "StrongPassword123"
    assert verify_password("StrongPassword123", db_user.password_hash)

    # Tạo trùng username -> 409 Conflict
    r_dup_user = await client.post(
        "/api/v1/admin/users",
        json={
            "username": "analyst_03",
            "email": "other@bank.vn",
            "password": "StrongPassword123",
            "role": "ANALYST",
        },
        headers=h_admin,
    )
    assert r_dup_user.status_code == 409

    # Tạo trùng email -> 409 Conflict
    r_dup_email = await client.post(
        "/api/v1/admin/users",
        json={
            "username": "analyst_04",
            "email": "analyst03@bank.vn",
            "password": "StrongPassword123",
            "role": "ANALYST",
        },
        headers=h_admin,
    )
    assert r_dup_email.status_code == 409

    # 3. Tìm kiếm, lọc theo role=ANALYST, is_active=True
    r_list = await client.get(
        "/api/v1/admin/users",
        params={"role": "ANALYST", "is_active": True, "search": "analyst_03"},
        headers=h_admin,
    )
    assert r_list.status_code == 200
    assert r_list.json()["total"] == 1
    assert r_list.json()["items"][0]["username"] == "analyst_03"

    # 4. Cập nhật khóa tài khoản (is_active=False) và đặt lại mật khẩu (/reset-password)
    r_lock = await client.patch(
        f"/api/v1/admin/users/{new_uid}",
        json={"is_active": False},
        headers=h_admin,
    )
    assert r_lock.status_code == 200
    assert r_lock.json()["is_active"] is False

    # Tài khoản bị khóa không thể đăng nhập
    assert (
        await client.post(
            "/api/v1/auth/login",
            json={"username": "analyst_03", "password": "StrongPassword123"},
        )
    ).status_code == 401

    # Mở khóa lại và reset mật khẩu
    await client.patch(f"/api/v1/admin/users/{new_uid}", json={"is_active": True}, headers=h_admin)
    r_reset = await client.post(
        f"/api/v1/admin/users/{new_uid}/reset-password",
        json={"new_password": "ResetPassword999"},
        headers=h_admin,
    )
    assert r_reset.status_code == 200
    assert (
        await client.post(
            "/api/v1/auth/login",
            json={"username": "analyst_03", "password": "ResetPassword999"},
        )
    ).status_code == 200


async def test_credit_application_process_retry_and_close_lifecycle(client, session, monkeypatch):
    """Kiểm thử danh sách, chi tiết, tiếp nhận (/process), thử lại (/retry 1 doc & toàn bộ) và đóng hồ sơ (/close)."""
    admin, analyst1, analyst2 = await _seed_users(session)
    analyst2.is_active = False

    company = Company(
        company_name="Công ty Cổ phần Thép Hòa Bình",
        tax_code="0101234567",
        cif_code="CIF000001",
        industry="Sản xuất thép",
    )
    session.add(company)
    await session.flush()

    app_record = CreditApplication(
        company_id=company.company_id,
        requested_amount=50_000_000_000,
        currency="VND",
        loan_term_months=12,
        facility_type="Hạn mức tín dụng",
        loan_purpose="Bổ sung vốn lưu động",
        has_collateral=True,
        status=ApplicationStatus.ONBOARDED,
    )
    session.add(app_record)
    await session.flush()

    content_ok = DocumentContent(
        content_hash="a" * 64,
        mime_type="application/pdf",
        raw_storage_uri="s3://test/raw/bctc.pdf",
        file_size_bytes=1024,
        status=DocumentProcessingStatus.INDEXED,
        page_count=5,
    )
    content_fail = DocumentContent(
        content_hash="b" * 64,
        mime_type="application/pdf",
        raw_storage_uri="s3://test/raw/hdtd.pdf",
        file_size_bytes=2048,
        status=DocumentProcessingStatus.FAILED,
    )
    session.add_all([content_ok, content_fail])
    await session.flush()

    doc1 = SourceDocument(
        application_id=app_record.application_id,
        content_id=content_ok.content_id,
        doc_title="Báo cáo tài chính 2025",
        document_type="FINANCIAL_REPORT",
        source_url="dms://0101234567/bctc-2025.pdf",
    )
    doc2 = SourceDocument(
        application_id=app_record.application_id,
        content_id=content_fail.content_id,
        doc_title="Hợp đồng tín dụng mẫu",
        document_type="LEGAL",
        source_url="dms://0101234567/hdtd.pdf",
    )
    session.add_all([doc1, doc2])
    await session.commit()

    enqueued_payloads: list = []

    async def _fake_enqueue(payload, **kwargs):
        enqueued_payloads.append(payload)

    monkeypatch.setattr("app.modules.workspace.services.workspace_service.enqueue_job_payload", _fake_enqueue)

    h_admin = await _login(client, "admin_root", "AdminPass123")

    # 1. Danh sách & Chi tiết hồ sơ kèm tiến độ tài liệu
    r_list = await client.get(
        "/api/v1/credit/applications",
        params={"search": "0101234567", "status": "ONBOARDED"},
        headers=h_admin,
    )
    assert r_list.status_code == 200
    assert r_list.json()["total"] == 1
    item = r_list.json()["items"][0]
    assert item["company_name"] == "Công ty Cổ phần Thép Hòa Bình"
    assert item["total_documents"] == 2
    assert item["indexed_documents"] == 1
    assert item["failed_documents"] == 1

    r_detail = await client.get(f"/api/v1/credit/applications/{app_record.application_id}", headers=h_admin)
    assert r_detail.status_code == 200
    detail = r_detail.json()
    assert detail["company"]["tax_code"] == "0101234567"
    assert len(detail["documents"]) == 2

    # 2. Kiểm tra ràng buộc khi tiếp nhận hồ sơ (/process):
    # - Phân công cho user_id không tồn tại -> 404
    r_nonexistent = await client.post(
        f"/api/v1/credit/applications/{app_record.application_id}/process",
        json={"analyst_id": str(uuid.uuid4())},
        headers=h_admin,
    )
    assert r_nonexistent.status_code in (400, 404, 422)

    # - Phân công nhầm cho ADMIN -> 400
    r_assign_admin = await client.post(
        f"/api/v1/credit/applications/{app_record.application_id}/process",
        json={"analyst_id": str(admin.user_id)},
        headers=h_admin,
    )
    assert r_assign_admin.status_code in (400, 404, 422)

    # - Phân công cho ANALYST đã bị khóa (is_active=False) -> 400
    r_assign_locked = await client.post(
        f"/api/v1/credit/applications/{app_record.application_id}/process",
        json={"analyst_id": str(analyst2.user_id)},
        headers=h_admin,
    )
    assert r_assign_locked.status_code in (400, 404, 422)

    # 3. Tiếp nhận hồ sơ hợp lệ cho analyst1
    r_proc = await client.post(
        f"/api/v1/credit/applications/{app_record.application_id}/process",
        json={"analyst_id": str(analyst1.user_id)},
        headers=h_admin,
    )
    assert r_proc.status_code == 200, r_proc.text
    proc_data = r_proc.json()
    ws_id = uuid.UUID(proc_data["workspace_id"])
    assert proc_data["application_status"] == "IN_PROCESSING"
    assert proc_data["workspace_status"] == "CREATED"
    assert proc_data["assigned_analyst_id"] == str(analyst1.user_id)

    # TC_LA_026: tiếp nhận lại hồ sơ đã IN_PROCESSING -> 409, không enqueue thêm
    n_before = len(enqueued_payloads)
    r_again = await client.post(
        f"/api/v1/credit/applications/{app_record.application_id}/process",
        json={"analyst_id": str(analyst1.user_id)},
        headers=h_admin,
    )
    assert r_again.status_code == 409, r_again.text
    assert len(enqueued_payloads) == n_before

    # Xác nhận đã tạo Workspace, WorkspaceAssignment (ASSIGNED), gắn workspace_id cho SourceDocument và enqueue SyncDmsPayload
    assert len(enqueued_payloads) == 1
    assert isinstance(enqueued_payloads[0], SyncDmsPayload)
    assert enqueued_payloads[0].workspace_id == ws_id

    # Lấy PK trước expire_all(): truy cập thuộc tính ORM đã expire ngoài greenlet sẽ lỗi MissingGreenlet
    analyst1_id = analyst1.user_id
    doc1_id = doc1.doc_id
    doc2_id = doc2.doc_id
    content_fail_id = content_fail.content_id
    app_id = app_record.application_id
    session.expire_all()
    assignment = await session.scalar(
        select(WorkspaceAssignment).where(
            WorkspaceAssignment.workspace_id == ws_id,
            WorkspaceAssignment.analyst_id == analyst1_id,
        )
    )
    assert assignment is not None and assignment.status == AssignmentStatus.ASSIGNED
    db_doc1 = await session.get(SourceDocument, doc1_id)
    assert db_doc1 is not None and db_doc1.workspace_id == ws_id

    # 4. Cơ chế Retry Chế độ 1 (Retry 1 tài liệu lỗi cụ thể doc_id)
    enqueued_payloads.clear()
    r_retry_doc = await client.post(
        f"/api/v1/credit/applications/{app_id}/retry",
        json={"doc_id": str(doc2_id)},
        headers=h_admin,
    )
    assert r_retry_doc.status_code == 200, r_retry_doc.text
    assert len(enqueued_payloads) == 1
    assert isinstance(enqueued_payloads[0], IngestDocumentPayload)
    assert enqueued_payloads[0].content_id == content_fail_id
    assert enqueued_payloads[0].force is True

    session.expire_all()
    refreshed_fail = await session.get(DocumentContent, content_fail_id)
    assert refreshed_fail is not None and refreshed_fail.status == DocumentProcessingStatus.PENDING

    # Đặt lại FAILED để test Chế độ 2 (Retry toàn bộ hồ sơ doc_id = null)
    refreshed_fail.status = DocumentProcessingStatus.FAILED
    await session.commit()
    enqueued_payloads.clear()

    r_retry_all = await client.post(
        f"/api/v1/credit/applications/{app_id}/retry",
        json={"doc_id": None},
        headers=h_admin,
    )
    assert r_retry_all.status_code == 200, r_retry_all.text
    assert len(enqueued_payloads) == 1
    assert isinstance(enqueued_payloads[0], SyncDmsPayload)
    assert enqueued_payloads[0].workspace_id == ws_id
    assert enqueued_payloads[0].force is True

    session.expire_all()
    refreshed_fail2 = await session.get(DocumentContent, content_fail_id)
    assert refreshed_fail2 is not None and refreshed_fail2.status == DocumentProcessingStatus.PENDING

    # 5. Đóng hồ sơ tín dụng (/close) -> chuyển cả CreditApplication và Workspace sang CLOSED
    r_close = await client.post(
        f"/api/v1/credit/applications/{app_id}/close",
        json={"reason": "Hoàn tất thẩm định tín dụng"},
        headers=h_admin,
    )
    assert r_close.status_code == 200, r_close.text
    close_data = r_close.json()
    assert close_data["status"] == "CLOSED"
    assert close_data["workspace_status"] == "CLOSED"

    session.expire_all()
    db_app = await session.get(CreditApplication, app_id)
    db_ws = await session.get(Workspace, ws_id)
    assert db_app is not None and db_app.status == ApplicationStatus.CLOSED
    assert db_ws is not None and db_ws.status == WorkspaceStatus.CLOSED

    # TC_LA_040: đóng lại hồ sơ đã CLOSED -> 409
    r_close2 = await client.post(f"/api/v1/credit/applications/{app_id}/close", json={}, headers=h_admin)
    assert r_close2.status_code == 409, r_close2.text
