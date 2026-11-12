"""API end-to-end mỏng: đăng nhập, phân quyền workspace (NFR-002), SSE stub, health."""

import httpx
import pytest
from sqlalchemy import select

from app.core.enums import (
    AssignmentStatus,
    RunStatus,
    TerminationReason,
    TurnStatus,
    UserRole,
    WorkspaceStatus,
)
from app.core.security import hash_password
from app.modules.conversation.models import Bookmark, ConversationThread, InteractionTurn
from app.modules.credit.models import Company, CreditApplication
from app.modules.identity.models import User
from app.modules.investigation.models import InvestigationRun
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


async def test_conversation_thread_and_turn_lifecycle(client, session):
    import uuid

    ws = await _setup(session)
    h_a1 = await _login(client, "a1")
    h_a2 = await _login(client, "a2")

    threads_url = f"/api/v1/workspaces/{ws.workspace_id}/threads"

    # 1. Tạo thread rỗng (không truyền title và initial_query)
    r_empty = await client.post(threads_url, json={}, headers=h_a1)
    assert r_empty.status_code == 201, r_empty.text
    empty_thread = r_empty.json()
    assert empty_thread["title"] == "Cuộc trò chuyện mới"
    assert empty_thread["turns"] == []

    # 2. Tạo thread kèm initial_query (tự sinh title và turn đầu tiên trong 1 transaction)
    q1 = "Doanh thu năm 2023 của công ty là bao nhiêu?"
    r_init = await client.post(threads_url, json={"initial_query": q1}, headers=h_a1)
    assert r_init.status_code == 201, r_init.text
    init_thread = r_init.json()
    thread_id = init_thread["thread_id"]
    assert init_thread["title"] == q1
    assert len(init_thread["turns"]) == 1
    assert init_thread["turns"][0]["user_query"] == q1
    assert init_thread["turns"][0]["status"] == "COMPLETED"
    assert "[Phản hồi mô phỏng]" in init_thread["turns"][0]["final_answer"]

    # 3. Gửi lượt hỏi đáp thứ 2 vào empty_thread -> empty_thread phải được touch updated_at lên đầu danh sách
    empty_tid = empty_thread["thread_id"]
    q2 = "Kế hoạch trả nợ của họ như thế nào?"
    r_turn = await client.post(
        f"{threads_url}/{empty_tid}/turns",
        json={"query": q2},
        headers=h_a1,
    )
    assert r_turn.status_code == 201, r_turn.text
    turn_data = r_turn.json()
    assert turn_data["thread_id"] == empty_tid
    assert turn_data["user_query"] == q2
    assert turn_data["status"] == "COMPLETED"
    assert q2 in turn_data["final_answer"]

    # 4. Gửi thêm câu hỏi thứ 2 vào init_thread và kiểm tra GET chi tiết thread (sắp xếp tăng dần created_at)
    q3 = "Công ty có nợ xấu tại CIC không?"
    r_turn2 = await client.post(
        f"{threads_url}/{thread_id}/turns",
        json={"query": q3},
        headers=h_a1,
    )
    assert r_turn2.status_code == 201, r_turn2.text

    r_detail = await client.get(f"{threads_url}/{thread_id}", headers=h_a1)
    assert r_detail.status_code == 200
    detail_data = r_detail.json()
    assert detail_data["thread_id"] == thread_id
    assert [t["user_query"] for t in detail_data["turns"]] == [q1, q3]

    # Kiểm tra danh sách threads: init_thread vừa được touch sau cùng nên nằm ở vị trí đầu tiên
    r_list = await client.get(threads_url, headers=h_a1)
    assert r_list.status_code == 200
    assert r_list.json()[0]["thread_id"] == thread_id

    # 5. Kiểm tra lỗi 404 khi thread không tồn tại và 403 khi chuyên viên a2 không có quyền
    fake_tid = str(uuid.uuid4())
    assert (await client.get(f"{threads_url}/{fake_tid}", headers=h_a1)).status_code == 404
    assert (
        await client.post(f"{threads_url}/{fake_tid}/turns", json={"query": "Hỏi"}, headers=h_a1)
    ).status_code == 404

    assert (await client.post(threads_url, json={"initial_query": "Hỏi"}, headers=h_a2)).status_code == 403
    assert (await client.get(f"{threads_url}/{thread_id}", headers=h_a2)).status_code == 403
    assert (
        await client.post(f"{threads_url}/{thread_id}/turns", json={"query": "Hỏi"}, headers=h_a2)
    ).status_code == 403



async def test_audit_is_admin_only(client, session):
    await _setup(session)
    assert (await client.get("/api/v1/audit/external-queries", headers=await _login(client, "a1"))).status_code == 403
    assert (await client.get("/api/v1/audit/external-queries", headers=await _login(client, "adm"))).status_code == 200


async def test_sse_stub_streams_and_closes_run(client, session, monkeypatch):
    from tests.fakes import FakeLLMGateway

    fake_llm = FakeLLMGateway(
        [
            FakeLLMGateway.answer("INVESTIGATE"),
            FakeLLMGateway.answer("Phân tích bước 0 hoàn tất."),
        ]
    )
    monkeypatch.setattr(
        "app.modules.conversation.services.conversation_service.get_llm_gateway",
        lambda: fake_llm,
    )

    ws = await _setup(session)
    h = await _login(client, "a1")
    r_thread = await client.post(
        f"/api/v1/workspaces/{ws.workspace_id}/threads", json={}, headers=h
    )
    assert r_thread.status_code == 201
    thread_id = r_thread.json()["thread_id"]

    r = await client.post(
        f"/api/v1/workspaces/{ws.workspace_id}/threads/{thread_id}/ask",
        json={"query": "Phân tích dòng tiền?"},
        headers=h,
    )
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    assert "event: turn_started" in r.text
    assert "event: run_started" in r.text and "event: final" in r.text


async def test_investigation_step0_and_cancel_lifecycle(client, session, monkeypatch):
    import asyncio
    import uuid

    from app.modules.investigation.services.investigation_service import (
        InvestigationService,
    )
    from tests.fakes.llm import FakeLLMGateway

    step0_chunks = [
        "Bước 0: ",
        "Đánh giá dòng tiền hoạt động kinh doanh và lịch sử trả nợ CIC khả quan.",
    ]
    fake_llm = FakeLLMGateway(
        [
            FakeLLMGateway.intent("INVESTIGATE", logprob=-0.01),
            FakeLLMGateway.stream_chunks(step0_chunks, cached_tokens=64),
        ]
    )
    monkeypatch.setattr(
        "app.modules.conversation.services.conversation_service.get_llm_gateway",
        lambda: fake_llm,
    )

    ws = await _setup(session)
    ws_id = ws.workspace_id
    h = await _login(client, "a1")
    a1 = await session.scalar(select(User).where(User.username == "a1"))
    a1_id = a1.user_id

    r_thread = await client.post(
        f"/api/v1/workspaces/{ws_id}/threads", json={}, headers=h
    )
    assert r_thread.status_code == 201
    thread_id = uuid.UUID(r_thread.json()["thread_id"])

    # 1. Luồng INVESTIGATE Bước 0 qua endpoint /turns/stream
    r_stream = await client.post(
        f"/api/v1/workspaces/{ws_id}/threads/{thread_id}/turns/stream",
        json={"query": "Phân tích dòng tiền và lịch sử CIC của doanh nghiệp?"},
        headers=h,
    )
    assert r_stream.status_code == 200
    assert r_stream.headers["content-type"].startswith("text/event-stream")
    assert "event: turn_started" in r_stream.text
    assert "event: intent_decided" in r_stream.text
    assert "event: run_started" in r_stream.text
    assert "event: step" in r_stream.text
    assert "event: token" in r_stream.text
    assert "event: final" in r_stream.text

    # Xác nhận SharedPrefixPrompt giữa Call 1 và Call 2
    assert len(fake_llm.calls) == 2
    call1_msgs = fake_llm.calls[0]["messages"]
    call2_msgs = fake_llm.calls[1]["messages"]
    assert call1_msgs[: len(call2_msgs)] == call2_msgs

    # Xác nhận trạng thái trong DB cho cả InteractionTurn và InvestigationRun
    session.expire_all()
    db_turn = await session.scalar(
        select(InteractionTurn).where(InteractionTurn.thread_id == thread_id)
    )
    assert db_turn is not None
    assert db_turn.status == TurnStatus.COMPLETED
    assert db_turn.final_answer == "".join(step0_chunks).strip()
    assert db_turn.investigation_run_id is not None

    db_run = await session.get(InvestigationRun, db_turn.investigation_run_id)
    assert db_run is not None
    assert db_run.status == RunStatus.COMPLETED
    assert db_run.iteration_steps == 1
    assert db_run.termination_reason in {
        TerminationReason.GOAL_REACHED,
        TerminationReason.ANSWERED_FROM_CONTEXT,
    }
    assert db_run.completed_at is not None

    # 2. Kiểm thử Hủy (Cancel) khi InvestigationRun đang RUNNING qua endpoint /cancel
    running_turn = InteractionTurn(
        thread_id=thread_id,
        user_id=a1_id,
        user_query="Đang phân tích báo cáo tài chính...",
        status=TurnStatus.PROCESSING,
    )
    session.add(running_turn)
    await session.commit()
    running_turn_id = running_turn.turn_id

    running_run_id = await InvestigationService(llm=fake_llm).start_run_for_turn(
        running_turn_id
    )

    r_cancel = await client.post(
        f"/api/v1/workspaces/{ws_id}/threads/{thread_id}/turns/{running_turn_id}/cancel",
        headers=h,
    )
    assert r_cancel.status_code == 200
    assert r_cancel.json()["status"] == "CANCELED"

    session.expire_all()
    canceled_turn = await session.get(InteractionTurn, running_turn_id)
    canceled_run = await session.get(InvestigationRun, running_run_id)
    assert canceled_turn is not None and canceled_turn.status == TurnStatus.CANCELED
    assert canceled_run is not None and canceled_run.status == RunStatus.CANCELED
    assert canceled_run.termination_reason == TerminationReason.USER_ABORTED
    assert canceled_run.completed_at is not None

    # 3. Kiểm thử Hủy giữa chừng khi đang stream Bước 0 (asyncio.CancelledError)
    mid_stream_turn = InteractionTurn(
        thread_id=thread_id,
        user_id=a1_id,
        user_query="Đang chạy Bước 0 thì bị ngắt...",
        status=TurnStatus.PROCESSING,
    )
    session.add(mid_stream_turn)
    await session.commit()
    mid_stream_turn_id = mid_stream_turn.turn_id
    mid_stream_query = mid_stream_turn.user_query

    fake_llm_abort = FakeLLMGateway(
        [
            FakeLLMGateway.stream_chunks(
                ["Đoạn 1 đã stream...", "Đoạn 2 bị hủy"],
                cancel_after_chunk=1,
            )
        ]
    )
    with pytest.raises(asyncio.CancelledError):
        async for _ in InvestigationService(llm=fake_llm_abort).execute_step0_for_turn(
            turn_id=mid_stream_turn_id,
            workspace_id=ws_id,
            query=mid_stream_query,
            base_messages=call2_msgs,
        ):
            pass

    session.expire_all()
    aborted_turn = await session.get(InteractionTurn, mid_stream_turn_id)
    assert aborted_turn is not None
    assert aborted_turn.status == TurnStatus.CANCELED
    assert aborted_turn.investigation_run_id is not None
    aborted_run = await session.get(InvestigationRun, aborted_turn.investigation_run_id)
    assert aborted_run is not None
    assert aborted_run.status == RunStatus.CANCELED
    assert aborted_run.termination_reason == TerminationReason.USER_ABORTED
    assert aborted_run.completed_at is not None


async def test_turns_stream_all_branches_and_cancel_endpoint(client, session, monkeypatch):
    import json
    import uuid

    from app.modules.conversation.services.intent_gate_service import (
        OUT_OF_SCOPE_DETERMINISTIC_MESSAGE,
    )
    from tests.fakes.llm import FakeLLMGateway

    ws = await _setup(session)
    ws_id = ws.workspace_id
    h_a1 = await _login(client, "a1")
    h_a2 = await _login(client, "a2")
    a1 = await session.scalar(select(User).where(User.username == "a1"))
    a1_id = a1.user_id

    r_thread = await client.post(
        f"/api/v1/workspaces/{ws_id}/threads", json={}, headers=h_a1
    )
    assert r_thread.status_code == 201
    thread_id = uuid.UUID(r_thread.json()["thread_id"])
    stream_url = f"/api/v1/workspaces/{ws_id}/threads/{thread_id}/turns/stream"

    def _parse_sse_events(raw_text: str) -> list[dict]:
        events = []
        for block in raw_text.strip().split("\n\n"):
            for line in block.splitlines():
                if line.startswith("data:"):
                    events.append(json.loads(line[5:].strip()))
        return events

    # 1. Nhánh OUT_OF_SCOPE qua /turns/stream -> 1 LLM call, Turn.status = OUT_OF_SCOPE, Run = None
    llm_oos = FakeLLMGateway([FakeLLMGateway.intent("OUT_OF_SCOPE", logprob=-0.02)])
    monkeypatch.setattr(
        "app.modules.conversation.services.conversation_service.get_llm_gateway",
        lambda: llm_oos,
    )
    r_oos = await client.post(
        stream_url, json={"query": "Hôm nay giá vàng bao nhiêu?"}, headers=h_a1
    )
    assert r_oos.status_code == 200
    evs_oos = _parse_sse_events(r_oos.text)
    assert [e["type"] for e in evs_oos] == [
        "turn_started",
        "status",
        "intent_decided",
        "token",
        "final",
    ]
    assert evs_oos[2]["intent"] == "OUT_OF_SCOPE"
    assert evs_oos[-1]["run_id"] is None
    assert evs_oos[-1]["turn"]["status"] == "OUT_OF_SCOPE"
    assert evs_oos[-1]["turn"]["investigation_run_id"] is None
    assert evs_oos[-1]["turn"]["final_answer"] == OUT_OF_SCOPE_DETERMINISTIC_MESSAGE
    assert len(llm_oos.calls) == 1

    session.expire_all()
    oos_turn_id = uuid.UUID(evs_oos[0]["turn_id"])
    db_oos_turn = await session.get(InteractionTurn, oos_turn_id)
    assert db_oos_turn is not None
    assert db_oos_turn.status == TurnStatus.OUT_OF_SCOPE
    assert db_oos_turn.investigation_run_id is None

    # 2. Nhánh CHITCHAT qua /turns/stream -> 2 LLM calls, Turn.status = COMPLETED, Run = None
    chitchat_chunks = ["Xin chào chuyên viên, ", "bạn có thể đặt câu hỏi về hồ sơ vay."]
    llm_chat = FakeLLMGateway(
        [
            FakeLLMGateway.intent("CHITCHAT", logprob=-0.03),
            FakeLLMGateway.stream_chunks(chitchat_chunks, cached_tokens=48),
        ]
    )
    monkeypatch.setattr(
        "app.modules.conversation.services.conversation_service.get_llm_gateway",
        lambda: llm_chat,
    )
    r_chat = await client.post(
        stream_url, json={"query": "Xin chào trợ lý AI!"}, headers=h_a1
    )
    assert r_chat.status_code == 200
    evs_chat = _parse_sse_events(r_chat.text)
    assert evs_chat[0]["type"] == "turn_started"
    assert evs_chat[2]["type"] == "intent_decided" and evs_chat[2]["intent"] == "CHITCHAT"
    assert not any(e["type"] == "run_started" for e in evs_chat)
    assert evs_chat[-1]["type"] == "final"
    assert evs_chat[-1]["run_id"] is None
    assert evs_chat[-1]["turn"]["status"] == "COMPLETED"
    assert evs_chat[-1]["turn"]["investigation_run_id"] is None
    assert evs_chat[-1]["turn"]["final_answer"] == "".join(chitchat_chunks).strip()
    assert len(llm_chat.calls) == 2
    assert llm_chat.calls[1]["params"]["enable_thinking"] is False

    session.expire_all()
    chat_turn_id = uuid.UUID(evs_chat[0]["turn_id"])
    db_chat_turn = await session.get(InteractionTurn, chat_turn_id)
    assert db_chat_turn is not None
    assert db_chat_turn.status == TurnStatus.COMPLETED
    assert db_chat_turn.investigation_run_id is None

    # 3. Kiểm thử /turns/{turn_id}/cancel khi Turn đang PROCESSING tại bước Intent (chưa có Run)
    pending_turn = InteractionTurn(
        thread_id=thread_id,
        user_id=a1_id,
        user_query="Câu hỏi đang phân loại ý định...",
        status=TurnStatus.PROCESSING,
    )
    session.add(pending_turn)
    await session.commit()
    pending_turn_id = pending_turn.turn_id

    cancel_url = (
        f"/api/v1/workspaces/{ws_id}/threads/{thread_id}"
        f"/turns/{pending_turn_id}/cancel"
    )
    # Chuyên viên a2 không có quyền truy cập workspace -> 403
    assert (await client.post(cancel_url, headers=h_a2)).status_code == 403

    # Chuyên viên a1 hủy thành công -> 200, status = CANCELED, investigation_run_id = None
    r_cancel = await client.post(cancel_url, headers=h_a1)
    assert r_cancel.status_code == 200
    canceled_json = r_cancel.json()
    assert canceled_json["status"] == "CANCELED"
    assert canceled_json["investigation_run_id"] is None
    assert "Đã dừng phản hồi" in (canceled_json["final_answer"] or "")

    session.expire_all()
    db_canceled_turn = await session.get(InteractionTurn, pending_turn_id)
    assert db_canceled_turn is not None
    assert db_canceled_turn.status == TurnStatus.CANCELED
    assert db_canceled_turn.investigation_run_id is None

    # 4. Kiểm tra lỗi 400 (query rỗng) và 404 (thread/turn không tồn tại) trên /turns/stream & /cancel
    assert (
        await client.post(stream_url, json={"query": "   "}, headers=h_a1)
    ).status_code == 400
    fake_id = uuid.uuid4()
    assert (
        await client.post(
            f"/api/v1/workspaces/{ws_id}/threads/{fake_id}/turns/stream",
            json={"query": "Hỏi"},
            headers=h_a1,
        )
    ).status_code == 404
    assert (
        await client.post(
            f"/api/v1/workspaces/{ws_id}/threads/{thread_id}/turns/{fake_id}/cancel",
            headers=h_a1,
        )
    ).status_code == 404


async def test_health(client):
    assert (await client.get("/health")).json() == {"status": "ok"}
    assert "x-request-id" in (await client.get("/health")).headers
