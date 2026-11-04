"""API end-to-end mỏng: đăng nhập, phân quyền workspace (NFR-002), SSE stub, health."""

import httpx
import pytest
from sqlalchemy import select

from app.core.enums import AssignmentStatus, TurnStatus, UserRole, WorkspaceStatus
from app.core.security import hash_password
from app.modules.conversation.models import Bookmark, ConversationThread, InteractionTurn
from app.modules.credit.models import Company, CreditApplication
from app.modules.identity.models import User
from app.modules.workspace.models import Workspace, WorkspaceAssignment

pytestmark = pytest.mark.integration


@pytest.fixture
async def client(session):
    from app.run_api import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        yield c


async def _setup(session):
    admin = User(username="adm", email="a@x", password_hash=hash_password("pw"), role=UserRole.ADMIN)
    a1 = User(username="a1", email="a1@x", password_hash=hash_password("pw"), role=UserRole.ANALYST)
    a2 = User(username="a2", email="a2@x", password_hash=hash_password("pw"), role=UserRole.ANALYST)
    co = Company(company_name="C", tax_code="01")
    session.add_all([admin, a1, a2, co])
    await session.flush()
    app_ = CreditApplication(company_id=co.company_id, requested_amount=1, loan_term_months=1, facility_type="vay món")
    session.add(app_)
    await session.flush()
    ws = Workspace(credit_application_id=app_.application_id, title="WS", status=WorkspaceStatus.READY)
    session.add(ws)
    await session.flush()
    session.add(WorkspaceAssignment(workspace_id=ws.workspace_id, admin_id=admin.user_id, analyst_id=a1.user_id,
                                    status=AssignmentStatus.ASSIGNED))
    await session.commit()
    return ws


async def _login(client, username):
    r = await client.post("/api/v1/auth/login", json={"username": username, "password": "pw"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def test_login_failure_and_me(client, session):
    await _setup(session)
    # Sai mật khẩu hoặc sai username -> 401
    assert (await client.post("/api/v1/auth/login", json={"username": "a1", "password": "bad"})).status_code == 401
    assert (await client.post("/api/v1/auth/login", json={"username": "nonexistent", "password": "pw"})).status_code == 401

    # Đăng nhập thành công cho cả ADMIN và ANALYST (kèm strip khoảng trắng username)
    r_adm = await client.post("/api/v1/auth/login", json={"username": "  adm  ", "password": "pw"})
    assert r_adm.status_code == 200
    assert r_adm.json()["user"]["role"] == "ADMIN"
    assert r_adm.json()["access_token"]

    r_analyst = await client.post("/api/v1/auth/login", json={"username": "a1", "password": "pw"})
    assert r_analyst.status_code == 200
    assert r_analyst.json()["user"]["role"] == "ANALYST"

    h = {"Authorization": f"Bearer {r_analyst.json()['access_token']}"}
    assert (await client.get("/api/v1/auth/me", headers=h)).json()["username"] == "a1"
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_inactive_user_blocked_on_login_and_me(client, session):
    await _setup(session)
    # Đang có token hợp lệ của a2
    h_a2 = await _login(client, "a2")
    assert (await client.get("/api/v1/auth/me", headers=h_a2)).status_code == 200

    # Khoá tài khoản a2 (is_active = False)
    u_a2 = await session.scalar(select(User).where(User.username == "a2"))
    u_a2.is_active = False
    await session.commit()

    # Token cũ gọi /auth/me bị chặn ngay với 401
    assert (await client.get("/api/v1/auth/me", headers=h_a2)).status_code == 401
    # Đăng nhập lại bằng tài khoản đã khoá cũng bị chặn 401
    assert (await client.post("/api/v1/auth/login", json={"username": "a2", "password": "pw"})).status_code == 401


async def test_change_password(client, session):
    await _setup(session)
    h = await _login(client, "a1")

    # Sai mật khẩu hiện tại -> 401
    r_bad = await client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "wrong", "new_password": "newpassword123"},
        headers=h,
    )
    assert r_bad.status_code == 401

    # Đúng mật khẩu hiện tại -> 204
    r_ok = await client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "pw", "new_password": "newpassword123"},
        headers=h,
    )
    assert r_ok.status_code == 204

    # Mật khẩu cũ không còn đăng nhập được, mật khẩu mới đăng nhập thành công
    assert (await client.post("/api/v1/auth/login", json={"username": "a1", "password": "pw"})).status_code == 401
    assert (await client.post("/api/v1/auth/login", json={"username": "a1", "password": "newpassword123"})).status_code == 200


async def test_workspace_access_rules(client, session):
    ws = await _setup(session)
    url = f"/api/v1/workspaces/{ws.workspace_id}"
    assert (await client.get(url, headers=await _login(client, "a1"))).status_code == 200
    assert (await client.get(url, headers=await _login(client, "a2"))).status_code == 403  # chưa được phân công

    ws_row = await session.scalar(select(Workspace))
    ws_row.status = WorkspaceStatus.CLOSED
    await session.commit()
    assert (await client.get(url, headers=await _login(client, "a1"))).status_code == 403  # hồ sơ đã đóng


async def test_list_my_workspaces(client, session):
    ws = await _setup(session)
    h_a1 = await _login(client, "a1")
    h_a2 = await _login(client, "a2")
    h_adm = await _login(client, "adm")

    # a1 thấy đúng 1 workspace được phân công
    r_a1 = await client.get("/api/v1/workspaces", headers=h_a1)
    assert r_a1.status_code == 200
    assert [item["workspace_id"] for item in r_a1.json()] == [str(ws.workspace_id)]

    # a2 chưa được phân công -> danh sách rỗng
    r_a2 = await client.get("/api/v1/workspaces", headers=h_a2)
    assert r_a2.status_code == 200
    assert r_a2.json() == []

    # admin không thuộc cổng analyst -> 403
    assert (await client.get("/api/v1/workspaces", headers=h_adm)).status_code == 403

    # Nếu có nhiều dòng ASSIGNED cho cùng (workspace, analyst) thì vẫn không bị nhân bản
    admin = await session.scalar(select(User).where(User.username == "adm"))
    a1 = await session.scalar(select(User).where(User.username == "a1"))
    session.add(
        WorkspaceAssignment(
            workspace_id=ws.workspace_id,
            admin_id=admin.user_id,
            analyst_id=a1.user_id,
            status=AssignmentStatus.ASSIGNED,
        )
    )
    await session.commit()
    r_dedup = await client.get("/api/v1/workspaces", headers=h_a1)
    assert len(r_dedup.json()) == 1

    # Khi thu hồi phân công (REVOKED) -> a1 không còn thấy ws
    assignments = (await session.scalars(select(WorkspaceAssignment))).all()
    for a in assignments:
        a.status = AssignmentStatus.REVOKED
    await session.commit()
    assert (await client.get("/api/v1/workspaces", headers=h_a1)).json() == []

    # Cấp lại phân công nhưng đóng workspace (CLOSED) -> cũng không hiển thị
    assignments[0].status = AssignmentStatus.ASSIGNED
    ws_row = await session.scalar(select(Workspace))
    ws_row.status = WorkspaceStatus.CLOSED
    await session.commit()
    assert (await client.get("/api/v1/workspaces", headers=h_a1)).json() == []


async def test_workspace_threads_and_bookmarks(client, session):
    ws = await _setup(session)
    a1 = await session.scalar(select(User).where(User.username == "a1"))
    a2 = await session.scalar(select(User).where(User.username == "a2"))

    thread = ConversationThread(workspace_id=ws.workspace_id, title="Thẩm định dòng tiền")
    session.add(thread)
    await session.flush()

    turn = InteractionTurn(
        thread_id=thread.thread_id,
        user_id=a1.user_id,
        user_query="Doanh thu năm 2025 là bao nhiêu?",
        final_answer="Doanh thu thuần năm 2025 đạt 120 tỷ đồng.",
        status=TurnStatus.COMPLETED,
    )
    session.add(turn)
    await session.flush()

    bm_a1 = Bookmark(user_id=a1.user_id, turn_id=turn.turn_id, note="Số liệu quan trọng")
    bm_a2 = Bookmark(user_id=a2.user_id, turn_id=turn.turn_id, note="Của a2")
    session.add_all([bm_a1, bm_a2])
    await session.commit()

    h_a1 = await _login(client, "a1")
    h_a2 = await _login(client, "a2")

    threads_url = f"/api/v1/workspaces/{ws.workspace_id}/threads"
    bookmarks_url = f"/api/v1/workspaces/{ws.workspace_id}/bookmarks"

    # a1 truy cập thành công threads & bookmarks
    r_threads = await client.get(threads_url, headers=h_a1)
    assert r_threads.status_code == 200
    threads_data = r_threads.json()
    assert len(threads_data) == 1
    assert threads_data[0]["thread_id"] == str(thread.thread_id)
    assert threads_data[0]["title"] == "Thẩm định dòng tiền"

    r_bms = await client.get(bookmarks_url, headers=h_a1)
    assert r_bms.status_code == 200
    bms_data = r_bms.json()
    assert len(bms_data) == 1
    assert bms_data[0]["bookmark_id"] == str(bm_a1.bookmark_id)
    assert bms_data[0]["turn_id"] == str(turn.turn_id)
    assert bms_data[0]["thread_id"] == str(thread.thread_id)
    assert bms_data[0]["thread_title"] == "Thẩm định dòng tiền"
    assert bms_data[0]["user_query"] == "Doanh thu năm 2025 là bao nhiêu?"
    assert bms_data[0]["final_answer"] == "Doanh thu thuần năm 2025 đạt 120 tỷ đồng."
    assert bms_data[0]["note"] == "Số liệu quan trọng"

    # a2 không được phân công -> 403 Forbidden trên cả 2 endpoint
    assert (await client.get(threads_url, headers=h_a2)).status_code == 403
    assert (await client.get(bookmarks_url, headers=h_a2)).status_code == 403


async def test_audit_is_admin_only(client, session):
    await _setup(session)
    assert (await client.get("/api/v1/audit/external-queries", headers=await _login(client, "a1"))).status_code == 403
    assert (await client.get("/api/v1/audit/external-queries", headers=await _login(client, "adm"))).status_code == 200


async def test_sse_stub_streams_and_closes_run(client, session):
    import uuid

    ws = await _setup(session)
    h = await _login(client, "a1")
    r = await client.post(f"/api/v1/workspaces/{ws.workspace_id}/threads/{uuid.uuid4()}/ask", json={"query": "?"}, headers=h)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    assert "event: run_started" in r.text and "event: final" in r.text


async def test_health(client):
    assert (await client.get("/health")).json() == {"status": "ok"}
    assert "x-request-id" in (await client.get("/health")).headers
