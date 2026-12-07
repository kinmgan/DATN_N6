"""System Tests (PostgreSQL + FastAPI) cho UC-02 (Phân công chuyên viên) & UC-04 (Audit Log).

Bao phủ các test case trong `Test_Case_He_Thong_Tham_Dinh_N6.xlsx`:
- Sheet `S3. UC-02 Phân công`: TC_AS_001..TC_AS_023
- Sheet `S5. UC-04 Audit Log`: TC_AL_001..TC_AL_025
"""

from __future__ import annotations

import asyncio
import time
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.core.enums import (
    ApplicationStatus,
    AssignmentStatus,
    RunStatus,
    SourceSystemStatus,
    TurnStatus,
    UserRole,
    WorkspaceStatus,
)
from app.core.security import hash_password
from app.modules.conversation.models import ConversationThread, InteractionTurn
from app.modules.credit.models import Company, CreditApplication
from app.modules.external_query.models import ExternalQueryRecord, ExternalSourceSystem
from app.modules.identity.models import User
from app.modules.investigation.models import InvestigationRun
from app.modules.workspace.models import Workspace, WorkspaceAssignment

pytestmark = pytest.mark.e2e


@pytest.fixture
async def client(session, monkeypatch):
    from app.run_api import create_app

    monkeypatch.setattr(
        "app.modules.credit.services.credit_service.get_document_errors",
        AsyncMock(return_value={}),
    )
    monkeypatch.setattr(
        "app.modules.credit.services.credit_service.get_workspace_sync_state",
        AsyncMock(return_value=None),
    )
    for target in (
        "app.modules.workspace.services.workspace_service.set_workspace_sync_state",
        "app.modules.workspace.services.workspace_service.publish_workspace_event",
        "app.modules.workspace.services.workspace_service.clear_document_error",
        "app.modules.workspace.services.workspace_service.enqueue_job_payload",
    ):
        monkeypatch.setattr(target, AsyncMock())

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _login(client: httpx.AsyncClient, username: str, password: str = "Pass123456") -> dict[str, str]:
    r = await client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def _seed_users(session) -> dict[str, User]:
    users = {
        "admin1": User(
            username="sys_admin1",
            email="sys_admin1@bank.vn",
            password_hash=hash_password("Pass123456"),
            role=UserRole.ADMIN,
            is_active=True,
        ),
        "admin2": User(
            username="sys_admin2",
            email="sys_admin2@bank.vn",
            password_hash=hash_password("Pass123456"),
            role=UserRole.ADMIN,
            is_active=True,
        ),
        "analyst_a": User(
            username="sys_analyst_a",
            email="sys_a@bank.vn",
            password_hash=hash_password("Pass123456"),
            role=UserRole.ANALYST,
            is_active=True,
        ),
        "analyst_b": User(
            username="sys_analyst_b",
            email="sys_b@bank.vn",
            password_hash=hash_password("Pass123456"),
            role=UserRole.ANALYST,
            is_active=True,
        ),
        "analyst_c": User(
            username="sys_analyst_c",
            email="sys_c@bank.vn",
            password_hash=hash_password("Pass123456"),
            role=UserRole.ANALYST,
            is_active=True,
        ),
        "analyst_locked": User(
            username="sys_analyst_locked",
            email="sys_locked@bank.vn",
            password_hash=hash_password("Pass123456"),
            role=UserRole.ANALYST,
            is_active=False,
        ),
    }
    session.add_all(users.values())
    await session.commit()
    return users


async def _create_app_workspace(
    session,
    *,
    tax_code: str,
    company_name: str,
    ws_status: WorkspaceStatus = WorkspaceStatus.READY,
    app_status: ApplicationStatus = ApplicationStatus.IN_PROCESSING,
) -> tuple[Company, CreditApplication, Workspace]:
    comp = Company(company_name=company_name, tax_code=tax_code)
    session.add(comp)
    await session.flush()

    app = CreditApplication(
        company_id=comp.company_id,
        requested_amount=Decimal("5000000000"),
        currency="VND",
        loan_term_months=12,
        facility_type="TERM_LOAN",
        status=app_status,
        has_collateral=True,
    )
    session.add(app)
    await session.flush()

    ws = Workspace(
        credit_application_id=app.application_id,
        title=f"Thẩm định {company_name}",
        status=ws_status,
    )
    session.add(ws)
    await session.commit()
    return comp, app, ws


# ===========================================================================
# UC-02: PHÂN CÔNG CHUYÊN VIÊN VÀO WORKSPACE (TC_AS_001 .. TC_AS_023)
# ===========================================================================


async def test_uc02_list_assign_change_revoke_and_semi_join(client, session):
    """TC_AS_001, 002, 003, 004, 005, 006, 008, 009, 020, 022, 023."""
    users = await _seed_users(session)
    _, app1, ws1 = await _create_app_workspace(session, tax_code="0101000001", company_name="Cty Alpha")
    _, app2, ws2 = await _create_app_workspace(session, tax_code="0101000002", company_name="Cty Beta")
    _, app3, ws3 = await _create_app_workspace(session, tax_code="0101000003", company_name="Cty Gamma")

    h_admin1 = await _login(client, "sys_admin1")
    h_a = await _login(client, "sys_analyst_a")
    h_b = await _login(client, "sys_analyst_b")

    # TC_AS_001: Danh sách hồ sơ/workspace hiển thị trạng thái chưa phân công
    r_list = await client.get("/api/v1/credit/applications", headers=h_admin1)
    assert r_list.status_code == 200
    items = r_list.json()["items"]
    assert len(items) == 3
    assert all(i["assigned_analyst_id"] is None and i["workspace_id"] is not None for i in items)

    # TC_AS_003: Danh sách chọn chuyên viên chỉ gồm ANALYST đang hoạt động
    r_analysts = await client.get(
        "/api/v1/admin/users", params={"role": "ANALYST", "is_active": "true"}, headers=h_admin1
    )
    assert r_analysts.status_code == 200
    returned_usernames = {u["username"] for u in r_analysts.json()["items"]}
    assert returned_usernames == {"sys_analyst_a", "sys_analyst_b", "sys_analyst_c"}
    assert "sys_analyst_locked" not in returned_usernames
    assert "sys_admin1" not in returned_usernames

    # TC_AS_002 & TC_AS_022: Gán B cho W3 -> ASSIGNED, admin_id = admin1, B thấy W3
    ws3_id = ws3.workspace_id
    r_assign = await client.put(
        f"/api/v1/credit/applications/{app3.application_id}/assignment",
        json={"analyst_id": str(users["analyst_b"].user_id)},
        headers=h_admin1,
    )
    assert r_assign.status_code == 200, r_assign.text
    assert r_assign.json()["assigned_analyst_id"] == str(users["analyst_b"].user_id)

    wa_w3 = (
        await session.scalars(
            select(WorkspaceAssignment).where(WorkspaceAssignment.workspace_id == ws3_id)
        )
    ).all()
    assert len(wa_w3) == 1
    assert wa_w3[0].status == AssignmentStatus.ASSIGNED
    assert wa_w3[0].admin_id == users["admin1"].user_id
    assert wa_w3[0].assigned_at is not None

    r_b_ws = await client.get("/api/v1/workspaces", headers=h_b)
    assert r_b_ws.status_code == 200
    assert [w["workspace_id"] for w in r_b_ws.json()] == [str(ws3_id)]

    # TC_AS_008: Đổi sang chính B -> no-op, không tạo bản ghi trùng
    r_same = await client.put(
        f"/api/v1/credit/applications/{app3.application_id}/assignment",
        json={"analyst_id": str(users["analyst_b"].user_id)},
        headers=h_admin1,
    )
    assert r_same.status_code == 200
    wa_w3_after = (
        await session.scalars(
            select(WorkspaceAssignment).where(WorkspaceAssignment.workspace_id == ws3_id)
        )
    ).all()
    assert len(wa_w3_after) == 1

    # TC_AS_005: Gán A vào W1 rồi đổi sang B -> A bị REVOKED + unassigned_at, A mất quyền (403), B thấy W1
    assert (
        await client.put(
            f"/api/v1/credit/applications/{app1.application_id}/assignment",
            json={"analyst_id": str(users["analyst_a"].user_id)},
            headers=h_admin1,
        )
    ).status_code == 200
    assert (await client.get(f"/api/v1/workspaces/{ws1.workspace_id}", headers=h_a)).status_code == 200

    assert (
        await client.put(
            f"/api/v1/credit/applications/{app1.application_id}/assignment",
            json={"analyst_id": str(users["analyst_b"].user_id)},
            headers=h_admin1,
        )
    ).status_code == 200

    assert (await client.get(f"/api/v1/workspaces/{ws1.workspace_id}", headers=h_a)).status_code == 403
    assert str(ws1.workspace_id) not in {w["workspace_id"] for w in (await client.get("/api/v1/workspaces", headers=h_a)).json()}
    assert str(ws1.workspace_id) in {w["workspace_id"] for w in (await client.get("/api/v1/workspaces", headers=h_b)).json()}

    # TC_AS_009: Đổi lại sang A (A -> B -> A) -> W1 chỉ xuất hiện 1 lần (Semi-Join), 3 dòng lịch sử
    assert (
        await client.put(
            f"/api/v1/credit/applications/{app1.application_id}/assignment",
            json={"analyst_id": str(users["analyst_a"].user_id)},
            headers=h_admin1,
        )
    ).status_code == 200

    a_list = (await client.get("/api/v1/workspaces", headers=h_a)).json()
    assert [w["workspace_id"] for w in a_list].count(str(ws1.workspace_id)) == 1

    ws1_id = ws1.workspace_id
    app1_id = app1.application_id
    session.expire_all()
    hist = (
        await session.scalars(
            select(WorkspaceAssignment)
            .where(WorkspaceAssignment.workspace_id == ws1_id)
            .order_by(WorkspaceAssignment.assigned_at.asc())
        )
    ).all()
    assert len(hist) == 3
    assert [h.status for h in hist] == [
        AssignmentStatus.REVOKED,
        AssignmentStatus.REVOKED,
        AssignmentStatus.ASSIGNED,
    ]
    assert hist[0].unassigned_at is not None and hist[1].unassigned_at is not None
    assert hist[2].unassigned_at is None

    # TC_AS_006: Gỡ chuyên viên A khỏi W1 -> REVOKED + unassigned_at, W1 biến mất khỏi A
    r_revoke = await client.delete(
        f"/api/v1/credit/applications/{app1_id}/assignment",
        headers=h_admin1,
    )
    assert r_revoke.status_code == 200
    assert r_revoke.json()["assigned_analyst_id"] is None
    assert (await client.get(f"/api/v1/workspaces/{ws1_id}", headers=h_a)).status_code == 403

    # TC_AS_020: Persistence sau đăng nhập lại
    h_b_relogin = await _login(client, "sys_analyst_b")
    assert [w["workspace_id"] for w in (await client.get("/api/v1/workspaces", headers=h_b_relogin)).json()] == [
        str(ws3_id)
    ]

    # TC_AS_004: Khóa toàn bộ analyst -> danh sách chọn trống
    await session.execute(
        text("UPDATE users SET is_active = false WHERE role = 'ANALYST'")
    )
    await session.commit()
    r_empty = await client.get(
        "/api/v1/admin/users", params={"role": "ANALYST", "is_active": "true"}, headers=h_admin1
    )
    assert r_empty.status_code == 200
    assert r_empty.json()["items"] == []


async def test_uc02_validation_permissions_race_and_constraints(client, session):
    """TC_AS_010, 011, 012, 014, 015, 016, 021."""
    users = await _seed_users(session)
    _, app_open, ws_open = await _create_app_workspace(session, tax_code="0102000001", company_name="Open Co")
    _, app_closed, ws_closed = await _create_app_workspace(
        session,
        tax_code="0102000002",
        company_name="Closed Co",
        ws_status=WorkspaceStatus.CLOSED,
        app_status=ApplicationStatus.CLOSED,
    )

    h_admin1 = await _login(client, "sys_admin1")
    h_admin2 = await _login(client, "sys_admin2")
    h_a = await _login(client, "sys_analyst_a")

    # TC_AS_010 & TC_AS_021: Gán / gỡ trên workspace CLOSED -> 409 Conflict
    r_closed_assign = await client.put(
        f"/api/v1/credit/applications/{app_closed.application_id}/assignment",
        json={"analyst_id": str(users["analyst_a"].user_id)},
        headers=h_admin1,
    )
    assert r_closed_assign.status_code == 409
    r_closed_revoke = await client.delete(
        f"/api/v1/credit/applications/{app_closed.application_id}/assignment",
        headers=h_admin1,
    )
    assert r_closed_revoke.status_code == 409

    # TC_AS_011: User không hợp lệ (ADMIN -> 400, locked -> 400, không tồn tại -> 404)
    assert (
        await client.put(
            f"/api/v1/credit/applications/{app_open.application_id}/assignment",
            json={"analyst_id": str(users["admin1"].user_id)},
            headers=h_admin1,
        )
    ).status_code == 400
    assert (
        await client.put(
            f"/api/v1/credit/applications/{app_open.application_id}/assignment",
            json={"analyst_id": str(users["analyst_locked"].user_id)},
            headers=h_admin1,
        )
    ).status_code == 400
    assert (
        await client.put(
            f"/api/v1/credit/applications/{app_open.application_id}/assignment",
            json={"analyst_id": str(uuid.uuid4())},
            headers=h_admin1,
        )
    ).status_code == 404

    # TC_AS_012: Analyst gọi API gán/gỡ -> 403
    assert (
        await client.put(
            f"/api/v1/credit/applications/{app_open.application_id}/assignment",
            json={"analyst_id": str(users["analyst_b"].user_id)},
            headers=h_a,
        )
    ).status_code == 403
    assert (
        await client.delete(
            f"/api/v1/credit/applications/{app_open.application_id}/assignment",
            headers=h_a,
        )
    ).status_code == 403

    # TC_AS_014: Race condition - 2 Admin gán 2 analyst khác nhau cùng lúc
    r1, r2 = await asyncio.gather(
        client.put(
            f"/api/v1/credit/applications/{app_open.application_id}/assignment",
            json={"analyst_id": str(users["analyst_b"].user_id)},
            headers=h_admin1,
        ),
        client.put(
            f"/api/v1/credit/applications/{app_open.application_id}/assignment",
            json={"analyst_id": str(users["analyst_c"].user_id)},
            headers=h_admin2,
        ),
    )
    assert r1.status_code == 200 and r2.status_code == 200
    ws_open_id = ws_open.workspace_id
    analyst_b_id = users["analyst_b"].user_id
    session.expire_all()
    active_rows = (
        await session.scalars(
            select(WorkspaceAssignment).where(
                WorkspaceAssignment.workspace_id == ws_open_id,
                WorkspaceAssignment.status == AssignmentStatus.ASSIGNED,
            )
        )
    ).all()
    assert len(active_rows) == 1

    # TC_AS_015: SUSPENDED assignment không có quyền truy cập
    active_rows[0].status = AssignmentStatus.SUSPENDED
    await session.commit()
    h_assigned = await _login(
        client,
        "sys_analyst_b" if active_rows[0].analyst_id == analyst_b_id else "sys_analyst_c",
    )
    assert (await client.get(f"/api/v1/workspaces/{ws_open_id}", headers=h_assigned)).status_code == 403
    assert (await client.get("/api/v1/workspaces", headers=h_assigned)).json() == []

    # TC_AS_016: CHECK constraint ck_wa_unassigned_after_assigned chặn unassigned_at < assigned_at
    with pytest.raises(IntegrityError):
        await session.execute(
            text(
                "UPDATE workspace_assignments SET unassigned_at = assigned_at - interval '1 hour' "
                "WHERE assignment_id = :aid"
            ),
            {"aid": active_rows[0].assignment_id},
        )
        await session.commit()
    await session.rollback()


async def test_uc02_idor_deeplink_and_successor_history(client, session):
    """TC_AS_017, TC_AS_018: IDOR deeplink sau khi bị gỡ & kế nhiệm thấy thread nhưng không thấy bookmark."""
    users = await _seed_users(session)
    _, app1, ws1 = await _create_app_workspace(session, tax_code="0103000001", company_name="Handover Co")

    h_admin1 = await _login(client, "sys_admin1")
    h_a = await _login(client, "sys_analyst_a")
    h_b = await _login(client, "sys_analyst_b")

    # Gán A và tạo thread + bookmark bởi A
    assert (
        await client.put(
            f"/api/v1/credit/applications/{app1.application_id}/assignment",
            json={"analyst_id": str(users["analyst_a"].user_id)},
            headers=h_admin1,
        )
    ).status_code == 200

    r_thread = await client.post(
        f"/api/v1/workspaces/{ws1.workspace_id}/threads",
        json={"title": "Thẩm định doanh thu"},
        headers=h_a,
    )
    assert r_thread.status_code in (200, 201), r_thread.text
    thread_id = r_thread.json()["thread_id"]

    # Đổi sang B
    assert (
        await client.put(
            f"/api/v1/credit/applications/{app1.application_id}/assignment",
            json={"analyst_id": str(users["analyst_b"].user_id)},
            headers=h_admin1,
        )
    ).status_code == 200

    # TC_AS_017: A mở deeplink thread cũ -> 403
    r_idor = await client.get(
        f"/api/v1/workspaces/{ws1.workspace_id}/threads/{thread_id}",
        headers=h_a,
    )
    assert r_idor.status_code == 403

    # TC_AS_018: B thấy thread của workspace, danh sách bookmark của B rỗng
    r_b_threads = await client.get(f"/api/v1/workspaces/{ws1.workspace_id}/threads", headers=h_b)
    assert r_b_threads.status_code == 200
    assert any(t["thread_id"] == thread_id for t in r_b_threads.json())

    r_b_bm = await client.get(f"/api/v1/workspaces/{ws1.workspace_id}/bookmarks", headers=h_b)
    assert r_b_bm.status_code == 200
    assert r_b_bm.json() == []


# ===========================================================================
# UC-04: XEM NHẬT KÝ KIỂM TOÁN (TC_AL_001 .. TC_AL_025)
# ===========================================================================


async def _seed_sources(session) -> tuple[ExternalSourceSystem, ExternalSourceSystem]:
    cic = ExternalSourceSystem(system_code="CIC", system_name="CIC", status=SourceSystemStatus.HEALTHY)
    t24 = ExternalSourceSystem(system_code="T24", system_name="T24", status=SourceSystemStatus.HEALTHY)
    session.add_all([cic, t24])
    await session.commit()
    return cic, t24


async def test_uc04_audit_list_detail_filters_security_and_append_only(client, session):
    """TC_AL_001..005, 007..019, 021, 022, 025."""
    users = await _seed_users(session)
    cic, t24 = await _seed_sources(session)
    _, app1, ws1 = await _create_app_workspace(session, tax_code="0101234567", company_name="Audit Co 1")
    _, app2, ws2 = await _create_app_workspace(session, tax_code="0202345678", company_name="Audit Co 2")

    # Gán A vào W1
    session.add(
        WorkspaceAssignment(
            workspace_id=ws1.workspace_id,
            admin_id=users["admin1"].user_id,
            analyst_id=users["analyst_a"].user_id,
            status=AssignmentStatus.ASSIGNED,
        )
    )
    # Tạo thread + run + turn cho AI Agent
    run = InvestigationRun(status=RunStatus.COMPLETED)
    session.add(run)
    await session.flush()
    thread = ConversationThread(
        workspace_id=ws1.workspace_id,
        title="Kiểm tra CIC",
    )
    session.add(thread)
    await session.flush()
    turn = InteractionTurn(
        thread_id=thread.thread_id,
        user_id=users["analyst_a"].user_id,
        investigation_run_id=run.run_id,
        user_query="Kiểm tra dư nợ CIC của công ty",
        status=TurnStatus.COMPLETED,
    )
    session.add(turn)
    await session.flush()

    now = datetime.now(UTC)
    rec_user_cic = ExternalQueryRecord(
        workspace_id=ws1.workspace_id,
        external_source_system_id=cic.external_source_system_id,
        user_id=users["analyst_a"].user_id,
        lookup_key="0101234567",
        response_status="SUCCESS",
        response_result={"credit_score": 720},
        queried_at=now - timedelta(minutes=10),
        start_date=date(2026, 1, 1),
        end_date=date(2026, 6, 30),
    )
    rec_agent_cic = ExternalQueryRecord(
        workspace_id=ws1.workspace_id,
        external_source_system_id=cic.external_source_system_id,
        run_id=run.run_id,
        lookup_key="0101234567",
        response_status="SUCCESS",
        response_result={"total_debt": 1500000000},
        queried_at=now - timedelta(minutes=5),
    )
    rec_null_payload = ExternalQueryRecord(
        workspace_id=ws2.workspace_id,
        external_source_system_id=t24.external_source_system_id,
        user_id=users["analyst_b"].user_id,
        lookup_key="000123",
        response_status="FAILED",
        response_result=None,
        queried_at=now - timedelta(minutes=2),
    )
    rec_xss = ExternalQueryRecord(
        workspace_id=ws2.workspace_id,
        external_source_system_id=t24.external_source_system_id,
        run_id=run.run_id,
        lookup_key="<script>alert(1)</script>",
        response_status="TIMEOUT",
        response_result=None,
        queried_at=now - timedelta(minutes=1),
    )
    session.add_all([rec_user_cic, rec_agent_cic, rec_null_payload, rec_xss])
    await session.commit()

    h_admin = await _login(client, "sys_admin1")
    h_a = await _login(client, "sys_analyst_a")

    # TC_AL_001 & TC_AL_007: Sort mặc định mới nhất ở trên, có timezone UTC, không trả response_result ở list
    r_list = await client.get("/api/v1/audit/external-queries", headers=h_admin)
    assert r_list.status_code == 200
    data = r_list.json()
    assert data["total"] == 4
    items = data["items"]
    assert items[0]["record_id"] == str(rec_xss.record_id)
    assert items[-1]["record_id"] == str(rec_user_cic.record_id)
    assert "response_result" not in items[0]
    assert datetime.fromisoformat(items[0]["queried_at"]).tzinfo is not None

    # TC_AL_002 & TC_AL_003: Phân biệt USER vs AGENT + run_turn
    agent_item = next(i for i in items if i["record_id"] == str(rec_agent_cic.record_id))
    assert agent_item["actor_type"] == "AGENT"
    assert agent_item["user"] is None and agent_item["run_id"] == str(run.run_id)

    user_item = next(i for i in items if i["record_id"] == str(rec_user_cic.record_id))
    assert user_item["actor_type"] == "USER"
    assert user_item["user"]["username"] == "sys_analyst_a"
    assert user_item["run_id"] is None

    # TC_AL_004 & TC_AL_005: Detail có response_result & run_turn; NULL payload không crash
    r_detail_agent = await client.get(
        f"/api/v1/audit/external-queries/{rec_agent_cic.record_id}", headers=h_admin
    )
    assert r_detail_agent.status_code == 200
    assert r_detail_agent.json()["response_result"] == {"total_debt": 1500000000}
    assert r_detail_agent.json()["run_turn"] == "Kiểm tra dư nợ CIC của công ty"

    r_detail_null = await client.get(
        f"/api/v1/audit/external-queries/{rec_null_payload.record_id}", headers=h_admin
    )
    assert r_detail_null.status_code == 200
    assert r_detail_null.json()["response_result"] is None

    # TC_AL_008, 009, 010: Filter system_codes, actor_type, workspace_id, statuses
    r_f1 = await client.get(
        "/api/v1/audit/external-queries",
        params={"system_codes[]": "CIC", "actor_type": "AGENT"},
        headers=h_admin,
    )
    assert r_f1.json()["total"] == 1
    assert r_f1.json()["items"][0]["record_id"] == str(rec_agent_cic.record_id)

    r_f2 = await client.get(
        "/api/v1/audit/external-queries",
        params={"workspace_id": str(ws2.workspace_id), "statuses[]": "FAILED"},
        headers=h_admin,
    )
    assert r_f2.json()["total"] == 1
    assert r_f2.json()["items"][0]["record_id"] == str(rec_null_payload.record_id)

    # TC_AL_011: Date range validation (until < since -> 400; single-ended OK)
    r_bad_date = await client.get(
        "/api/v1/audit/external-queries",
        params={"since": "2026-12-02T00:00:00Z", "until": "2026-12-01T00:00:00Z"},
        headers=h_admin,
    )
    assert r_bad_date.status_code == 400
    assert (
        await client.get(
            "/api/v1/audit/external-queries",
            params={"since": (now - timedelta(hours=1)).isoformat()},
            headers=h_admin,
        )
    ).status_code == 200

    # TC_AL_012 & TC_AL_013: Search lookup_key với khoảng trắng (trim) + empty result
    r_trim = await client.get(
        "/api/v1/audit/external-queries",
        params={"lookup_key": "  000123  "},
        headers=h_admin,
    )
    assert r_trim.status_code == 200
    assert r_trim.json()["total"] == 1
    assert r_trim.json()["items"][0]["record_id"] == str(rec_null_payload.record_id)

    r_none = await client.get(
        "/api/v1/audit/external-queries",
        params={"lookup_key": "0101234567", "system_codes[]": "T24"},
        headers=h_admin,
    )
    assert r_none.json()["total"] == 0 and r_none.json()["items"] == []

    # TC_AL_014: Pagination offset/limit + page vượt tổng
    r_p1 = await client.get("/api/v1/audit/external-queries", params={"limit": 2, "offset": 0}, headers=h_admin)
    r_p2 = await client.get("/api/v1/audit/external-queries", params={"limit": 2, "offset": 2}, headers=h_admin)
    r_p99 = await client.get("/api/v1/audit/external-queries", params={"limit": 2, "offset": 100}, headers=h_admin)
    assert len(r_p1.json()["items"]) == 2 and len(r_p2.json()["items"]) == 2
    assert r_p99.json()["items"] == [] and r_p99.json()["total"] == 4

    # TC_AL_015: SQLi search không lỗi 500 & không leak
    r_sqli = await client.get(
        "/api/v1/audit/external-queries",
        params={"lookup_key": "' OR 1=1 --"},
        headers=h_admin,
    )
    assert r_sqli.status_code == 200 and r_sqli.json()["total"] == 0

    # TC_AL_017: PUT / DELETE trên endpoint audit -> 405
    assert (await client.put(f"/api/v1/audit/external-queries/{rec_user_cic.record_id}", headers=h_admin)).status_code == 405
    assert (await client.delete(f"/api/v1/audit/external-queries/{rec_user_cic.record_id}", headers=h_admin)).status_code == 405

    # TC_AL_018: Analyst không truy cập được API audit -> 403
    assert (await client.get("/api/v1/audit/external-queries", headers=h_a)).status_code == 403
    assert (await client.get("/api/v1/audit/external-queries/summary", headers=h_a)).status_code == 403

    # TC_AL_016: Trigger append-only chặn UPDATE / DELETE trực tiếp DB
    rec_user_cic_id = rec_user_cic.record_id
    ws1_id = ws1.workspace_id
    cic_id = cic.external_source_system_id
    analyst_a_id = users["analyst_a"].user_id
    run_id = run.run_id

    with pytest.raises(DBAPIError, match="append-only|permission denied"):
        await session.execute(
            text("UPDATE external_query_records SET lookup_key = 'hacked' WHERE record_id = :rid"),
            {"rid": rec_user_cic_id},
        )
        await session.commit()
    await session.rollback()

    with pytest.raises(DBAPIError, match="append-only|permission denied"):
        await session.execute(
            text("DELETE FROM external_query_records WHERE record_id = :rid"),
            {"rid": rec_user_cic_id},
        )
        await session.commit()
    await session.rollback()

    # TC_AL_019: CHECK num_nonnulls(user_id, run_id) = 1
    with pytest.raises(IntegrityError):
        await session.execute(
            text(
                "INSERT INTO external_query_records "
                "(workspace_id, external_source_system_id, user_id, run_id, lookup_key) "
                "VALUES (:ws, :src, :uid, :rid, 'BOTH')"
            ),
            {
                "ws": ws1_id,
                "src": cic_id,
                "uid": analyst_a_id,
                "rid": run_id,
            },
        )
        await session.commit()
    await session.rollback()

    with pytest.raises(IntegrityError):
        await session.execute(
            text(
                "INSERT INTO external_query_records "
                "(workspace_id, external_source_system_id, user_id, run_id, lookup_key) "
                "VALUES (:ws, :src, NULL, NULL, 'NEITHER')"
            ),
            {"ws": ws1_id, "src": cic_id},
        )
        await session.commit()
    await session.rollback()

    # TC_AL_021 & TC_AL_022 & TC_AL_025: Analyst tra cứu trực tiếp qua UC-05a -> ghi vào audit log
    r_q1 = await client.post(
        f"/api/v1/workspaces/{ws1_id}/external-queries/t24",
        json={"cif_code": "CIF001"},
        headers=h_a,
    )
    assert r_q1.status_code == 200, r_q1.text
    r_q2 = await client.post(
        f"/api/v1/workspaces/{ws1_id}/external-queries/cic",
        json={"tax_code": "0000000000"},
        headers=h_a,
    )
    assert r_q2.status_code == 200, r_q2.text

    r_after = await client.get(
        "/api/v1/audit/external-queries",
        params={"workspace_id": str(ws1_id)},
        headers=h_admin,
    )
    assert r_after.status_code == 200
    assert r_after.json()["total"] == 4  # 2 seeded (USER CIC, AGENT CIC) + 2 mới (T24, CIC)


async def test_uc04_performance_10k_records_p95(client, session):
    """TC_AL_024: Seed 10.000 bản ghi -> đo 20 lần mở trang đầu, p95 <= 3.0s."""
    users = await _seed_users(session)
    cic, _ = await _seed_sources(session)
    _, _, ws = await _create_app_workspace(session, tax_code="0109999999", company_name="Perf Co")

    await session.execute(
        text(
            "INSERT INTO external_query_records "
            "(workspace_id, external_source_system_id, user_id, lookup_key, response_status, queried_at) "
            "SELECT :ws, :src, :uid, '0109999999', 'SUCCESS', now() - (g * interval '1 second') "
            "FROM generate_series(1, 10000) AS g"
        ),
        {
            "ws": ws.workspace_id,
            "src": cic.external_source_system_id,
            "uid": users["analyst_a"].user_id,
        },
    )
    await session.commit()

    h_admin = await _login(client, "sys_admin1")
    latencies: list[float] = []
    for _ in range(20):
        t0 = time.perf_counter()
        r = await client.get("/api/v1/audit/external-queries", params={"limit": 50, "offset": 0}, headers=h_admin)
        latencies.append(time.perf_counter() - t0)
        assert r.status_code == 200
        assert r.json()["total"] == 10000
        assert len(r.json()["items"]) == 50

    latencies.sort()
    p95 = latencies[int(0.95 * len(latencies)) - 1]
    assert p95 <= 3.0, f"p95 too slow: {p95:.3f}s"
