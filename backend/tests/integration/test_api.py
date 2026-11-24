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

    # Xác nhận SharedPrefixPrompt giữa Call 1 và Call 2 (Call 2 có thể được làm giàu thêm LOS header ở cuối system prompt)
    assert len(fake_llm.calls) == 2
    call1_msgs = fake_llm.calls[0]["messages"]
    call2_msgs = fake_llm.calls[1]["messages"]
    assert call2_msgs[0]["role"] == "system"
    assert call2_msgs[0]["content"].startswith(call1_msgs[0]["content"])
    assert call1_msgs[1 : len(call2_msgs)] == call2_msgs[1:]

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


async def test_uc08_bookmarks_and_uc09_feedbacks_end_to_end(client, session, monkeypatch):
    import uuid

    from app.core.enums import FeedbackReason, RatingEnum
    from app.modules.conversation.models import Feedback

    ws = await _setup(session)
    ws_id = ws.workspace_id
    a1 = await session.scalar(select(User).where(User.username == "a1"))
    admin = await session.scalar(select(User).where(User.username == "adm"))

    # Cấp thêm quyền cho chuyên viên a3 trên cùng workspace để kiểm tra cô lập bookmark/feedback theo user_id
    a3 = User(
        username="a3",
        email="a3@x",
        password_hash=hash_password("pw"),
        role=UserRole.ANALYST,
    )
    session.add(a3)
    await session.flush()
    session.add(
        WorkspaceAssignment(
            workspace_id=ws_id,
            admin_id=admin.user_id,
            analyst_id=a3.user_id,
            status=AssignmentStatus.ASSIGNED,
        )
    )

    # Tạo thêm 1 workspace và thread khác để test chống IDOR chéo workspace/thread
    other_app = CreditApplication(
        company_id=ws.credit_application_id,  # dummy reference fallback replaced below
        requested_amount=2,
        loan_term_months=12,
        facility_type="vay hạn mức",
    )
    co = await session.scalar(select(Company))
    other_app.company_id = co.company_id
    session.add(other_app)
    await session.flush()
    other_ws = Workspace(
        credit_application_id=other_app.application_id,
        title="WS2",
        status=WorkspaceStatus.READY,
    )
    session.add(other_ws)
    await session.flush()

    thread1 = ConversationThread(workspace_id=ws_id, title="Luồng thẩm định 1")
    thread2 = ConversationThread(workspace_id=ws_id, title="Luồng thẩm định 2")
    other_ws_thread = ConversationThread(
        workspace_id=other_ws.workspace_id, title="Luồng của WS khác"
    )
    session.add_all([thread1, thread2, other_ws_thread])
    await session.flush()

    completed_turn = InteractionTurn(
        thread_id=thread1.thread_id,
        user_id=a1.user_id,
        user_query="Tỷ lệ thanh toán hiện hành năm 2024 là bao nhiêu?",
        final_answer="Tỷ lệ thanh toán hiện hành năm 2024 đạt 1.45 lần.",
        status=TurnStatus.COMPLETED,
    )
    oos_turn = InteractionTurn(
        thread_id=thread1.thread_id,
        user_id=a1.user_id,
        user_query="Thời tiết hôm nay?",
        final_answer="Câu hỏi nằm ngoài phạm vi thẩm định tín dụng.",
        status=TurnStatus.OUT_OF_SCOPE,
    )
    processing_turn = InteractionTurn(
        thread_id=thread1.thread_id,
        user_id=a1.user_id,
        user_query="Đang xử lý...",
        status=TurnStatus.PROCESSING,
    )
    canceled_turn = InteractionTurn(
        thread_id=thread1.thread_id,
        user_id=a1.user_id,
        user_query="Đã hủy...",
        status=TurnStatus.CANCELED,
    )
    failed_turn = InteractionTurn(
        thread_id=thread1.thread_id,
        user_id=a1.user_id,
        user_query="Bị lỗi...",
        status=TurnStatus.FAILED,
    )
    turn_in_thread2 = InteractionTurn(
        thread_id=thread2.thread_id,
        user_id=a1.user_id,
        user_query="Câu hỏi ở thread 2",
        final_answer="Trả lời ở thread 2",
        status=TurnStatus.COMPLETED,
    )
    session.add_all(
        [
            completed_turn,
            oos_turn,
            processing_turn,
            canceled_turn,
            failed_turn,
            turn_in_thread2,
        ]
    )
    await session.commit()

    thread1_id = thread1.thread_id
    other_ws_thread_id = other_ws_thread.thread_id
    a1_id = a1.user_id
    completed_turn_id = completed_turn.turn_id
    oos_turn_id = oos_turn.turn_id
    processing_turn_id = processing_turn.turn_id
    canceled_turn_id = canceled_turn.turn_id
    failed_turn_id = failed_turn.turn_id
    turn_in_thread2_id = turn_in_thread2.turn_id

    h_a1 = await _login(client, "a1")
    h_a2 = await _login(client, "a2")  # Chuyên viên không thuộc workspace -> 403
    h_a3 = await _login(client, "a3")  # Chuyên viên cùng thuộc workspace

    bm_url = (
        f"/api/v1/workspaces/{ws_id}/threads/{thread1_id}"
        f"/turns/{completed_turn_id}/bookmark"
    )
    fb_url = (
        f"/api/v1/workspaces/{ws_id}/threads/{thread1_id}"
        f"/turns/{completed_turn_id}/feedback"
    )
    thread_detail_url = f"/api/v1/workspaces/{ws_id}/threads/{thread1_id}"
    ws_bookmarks_url = f"/api/v1/workspaces/{ws_id}/bookmarks"

    # =========================================================================
    # 1. KỊCH BẢN UC-08 (BOOKMARKS CRUD & ISOLATION)
    # =========================================================================
    # 1.1 Tạo bookmark mới kèm note -> 200 OK
    r_bm_create = await client.put(
        bm_url, json={"note": "  Số liệu thanh khoản cần lưu ý  "}, headers=h_a1
    )
    assert r_bm_create.status_code == 200, r_bm_create.text
    bm_created = r_bm_create.json()
    first_bm_id = bm_created["bookmark_id"]
    assert bm_created["turn_id"] == str(completed_turn_id)
    assert bm_created["user_id"] == str(a1_id)
    assert bm_created["note"] == "Số liệu thanh khoản cần lưu ý"

    # 1.2 Gọi lại PUT .../bookmark trên cùng (user_id, turn_id) -> Upsert giữ nguyên bookmark_id
    r_bm_update = await client.put(
        bm_url, json={"note": "Đã đối chiếu khớp BCTC kiểm toán 2024"}, headers=h_a1
    )
    assert r_bm_update.status_code == 200
    bm_updated = r_bm_update.json()
    assert bm_updated["bookmark_id"] == first_bm_id
    assert bm_updated["note"] == "Đã đối chiếu khớp BCTC kiểm toán 2024"

    # 1.3 Chuyên viên a3 tạo bookmark riêng trên cùng turn_id -> không ảnh hưởng và không lộ sang a1
    r_bm_a3 = await client.put(
        bm_url, json={"note": "Ghi chú riêng của chuyên viên a3"}, headers=h_a3
    )
    assert r_bm_a3.status_code == 200
    assert r_bm_a3.json()["bookmark_id"] != first_bm_id

    # 1.4 Gọi GET /threads/{thread_id} -> turns[i].bookmark trả đúng của chuyên viên đang đăng nhập
    r_th_a1 = await client.get(thread_detail_url, headers=h_a1)
    assert r_th_a1.status_code == 200
    turns_a1 = {t["turn_id"]: t for t in r_th_a1.json()["turns"]}
    assert turns_a1[str(completed_turn_id)]["bookmark"]["bookmark_id"] == first_bm_id
    assert (
        turns_a1[str(completed_turn_id)]["bookmark"]["note"]
        == "Đã đối chiếu khớp BCTC kiểm toán 2024"
    )

    r_th_a3 = await client.get(thread_detail_url, headers=h_a3)
    assert r_th_a3.status_code == 200
    turns_a3 = {t["turn_id"]: t for t in r_th_a3.json()["turns"]}
    assert (
        turns_a3[str(completed_turn_id)]["bookmark"]["note"]
        == "Ghi chú riêng của chuyên viên a3"
    )

    # 1.5 Gọi DELETE .../bookmark của a1 -> 204 No Content, sau đó GET /workspaces/{id}/bookmarks không còn
    r_bm_del = await client.delete(bm_url, headers=h_a1)
    assert r_bm_del.status_code == 204

    r_ws_bms_a1 = await client.get(ws_bookmarks_url, headers=h_a1)
    assert r_ws_bms_a1.status_code == 200
    assert r_ws_bms_a1.json() == []

    # Trong khi đó bookmark của a3 vẫn còn nguyên
    r_ws_bms_a3 = await client.get(ws_bookmarks_url, headers=h_a3)
    assert r_ws_bms_a3.status_code == 200
    assert len(r_ws_bms_a3.json()) == 1

    # =========================================================================
    # 2. KỊCH BẢN UC-09 (FEEDBACKS & LANGFUSE TELEMETRY SCORING)
    # =========================================================================
    recorded_scores: list[dict] = []

    class SpyTelemetry:
        def score(self, trace_id: str, name: str, value: float, comment: str | None = None):
            recorded_scores.append(
                {
                    "trace_id": trace_id,
                    "name": name,
                    "value": value,
                    "comment": comment,
                }
            )

    monkeypatch.setattr(
        "app.modules.conversation.services.conversation_service.get_telemetry",
        lambda: SpyTelemetry(),
    )

    # 2.1 Gửi PUT .../feedback với rating="GOOD", reasons=[] -> 200 OK + telemetry.score(value=1.0)
    r_fb_good = await client.put(
        fb_url, json={"rating": "GOOD", "reasons": []}, headers=h_a1
    )
    assert r_fb_good.status_code == 200, r_fb_good.text
    fb_good_data = r_fb_good.json()
    first_fb_id = fb_good_data["feedback_id"]
    assert fb_good_data["rating"] == "GOOD"
    assert fb_good_data["reasons"] == []
    assert fb_good_data["comment"] is None
    assert recorded_scores[-1] == {
        "trace_id": str(completed_turn_id),
        "name": "analyst_feedback",
        "value": 1.0,
        "comment": None,
    }

    # 2.2 Gửi PUT .../feedback với rating="BAD", reasons=[] (rỗng) -> bị chặn 400 Bad Request
    r_fb_bad_empty = await client.put(
        fb_url,
        json={"rating": "BAD", "reasons": [], "comment": "Thiếu mã lỗi"},
        headers=h_a1,
    )
    assert r_fb_bad_empty.status_code == 400

    # 2.3 Gửi PUT .../feedback với rating="BAD", reasons=["WRONG_CITATION", "CALCULATION_ERROR"], comment="Sai số liệu"
    # -> 200 OK, lưu đúng mảng enum vào DB (Upsert cùng feedback_id) & gọi telemetry.score(..., value=0.0)
    r_fb_bad = await client.put(
        fb_url,
        json={
            "rating": "BAD",
            "reasons": ["WRONG_CITATION", "CALCULATION_ERROR"],
            "comment": "Sai số liệu",
        },
        headers=h_a1,
    )
    assert r_fb_bad.status_code == 200, r_fb_bad.text
    fb_bad_data = r_fb_bad.json()
    assert fb_bad_data["feedback_id"] == first_fb_id
    assert fb_bad_data["rating"] == "BAD"
    assert fb_bad_data["reasons"] == ["WRONG_CITATION", "CALCULATION_ERROR"]
    assert fb_bad_data["comment"] == "Sai số liệu"
    assert recorded_scores[-1] == {
        "trace_id": str(completed_turn_id),
        "name": "analyst_feedback",
        "value": 0.0,
        "comment": "[WRONG_CITATION, CALCULATION_ERROR] Sai số liệu",
    }

    session.expire_all()
    db_fb = await session.get(Feedback, uuid.UUID(first_fb_id))
    assert db_fb is not None
    assert db_fb.rating == RatingEnum.BAD
    assert db_fb.reasons == [
        FeedbackReason.WRONG_CITATION,
        FeedbackReason.CALCULATION_ERROR,
    ]
    assert db_fb.comment == "Sai số liệu"

    # 2.4 Gọi PUT .../feedback lần nữa trên cùng (user_id, turn_id) đổi từ BAD sang GOOD -> Upsert thành công
    r_fb_to_good = await client.put(
        fb_url,
        json={"rating": "GOOD", "reasons": [], "comment": "Đã kiểm tra lại, số liệu đúng"},
        headers=h_a1,
    )
    assert r_fb_to_good.status_code == 200
    assert r_fb_to_good.json()["feedback_id"] == first_fb_id
    assert r_fb_to_good.json()["rating"] == "GOOD"
    assert r_fb_to_good.json()["reasons"] == []
    assert recorded_scores[-1]["value"] == 1.0

    # Kiểm tra GET /threads/{thread_id} trả kèm feedback của a1 nhưng không lộ sang a3
    r_th_fb_a1 = await client.get(thread_detail_url, headers=h_a1)
    turns_fb_a1 = {t["turn_id"]: t for t in r_th_fb_a1.json()["turns"]}
    assert turns_fb_a1[str(completed_turn_id)]["feedback"]["rating"] == "GOOD"

    r_th_fb_a3 = await client.get(thread_detail_url, headers=h_a3)
    turns_fb_a3 = {t["turn_id"]: t for t in r_th_fb_a3.json()["turns"]}
    assert turns_fb_a3[str(completed_turn_id)]["feedback"] is None

    # 2.5 Gọi DELETE .../feedback -> 204 No Content
    r_fb_del = await client.delete(fb_url, headers=h_a1)
    assert r_fb_del.status_code == 204

    r_th_after_del = await client.get(thread_detail_url, headers=h_a1)
    turns_after_del = {t["turn_id"]: t for t in r_th_after_del.json()["turns"]}
    assert turns_after_del[str(completed_turn_id)]["feedback"] is None

    # 2.6 Lượt hỏi đáp có status == OUT_OF_SCOPE vẫn được phép Bookmark & Feedback
    oos_bm_url = (
        f"/api/v1/workspaces/{ws_id}/threads/{thread1_id}"
        f"/turns/{oos_turn_id}/bookmark"
    )
    oos_fb_url = (
        f"/api/v1/workspaces/{ws_id}/threads/{thread1_id}"
        f"/turns/{oos_turn_id}/feedback"
    )
    assert (
        await client.put(oos_bm_url, json={"note": "Lưu OOS"}, headers=h_a1)
    ).status_code == 200
    assert (
        await client.put(oos_fb_url, json={"rating": "GOOD"}, headers=h_a1)
    ).status_code == 200

    # =========================================================================
    # 3. BẢO MẬT, CHỐNG IDOR & RÀNG BUỘC TRẠNG THÁI TURNSTATUS
    # =========================================================================
    # 3.1 Chặn Bookmark / Feedback trên Turn chưa hoàn thành (PROCESSING, CANCELED, FAILED) -> 400 Bad Request
    for incomplete_turn_id in (processing_turn_id, canceled_turn_id, failed_turn_id):
        inc_bm_url = (
            f"/api/v1/workspaces/{ws_id}/threads/{thread1_id}"
            f"/turns/{incomplete_turn_id}/bookmark"
        )
        inc_fb_url = (
            f"/api/v1/workspaces/{ws_id}/threads/{thread1_id}"
            f"/turns/{incomplete_turn_id}/feedback"
        )
        r_inc_bm = await client.put(inc_bm_url, json={"note": "Thử lưu"}, headers=h_a1)
        assert r_inc_bm.status_code == 400
        assert "đã hoàn thành" in r_inc_bm.json()["error"]["message"]

        r_inc_fb = await client.put(
            inc_fb_url, json={"rating": "GOOD", "reasons": []}, headers=h_a1
        )
        assert r_inc_fb.status_code == 400
        assert "đã hoàn thành" in r_inc_fb.json()["error"]["message"]

    # 3.2 Chống IDOR: turn_id thuộc thread2 nhưng gọi qua URL của thread1 -> 404 Not Found
    mismatched_turn_bm_url = (
        f"/api/v1/workspaces/{ws_id}/threads/{thread1_id}"
        f"/turns/{turn_in_thread2_id}/bookmark"
    )
    mismatched_turn_fb_url = (
        f"/api/v1/workspaces/{ws_id}/threads/{thread1_id}"
        f"/turns/{turn_in_thread2_id}/feedback"
    )
    assert (
        await client.put(mismatched_turn_bm_url, json={"note": "IDOR"}, headers=h_a1)
    ).status_code == 404
    assert (await client.delete(mismatched_turn_bm_url, headers=h_a1)).status_code == 404
    assert (
        await client.put(mismatched_turn_fb_url, json={"rating": "GOOD"}, headers=h_a1)
    ).status_code == 404
    assert (await client.delete(mismatched_turn_fb_url, headers=h_a1)).status_code == 404

    # 3.3 Chống IDOR: thread_id thuộc workspace khác nhưng gọi dưới ws_id hiện tại -> 404 Not Found
    mismatched_thread_bm_url = (
        f"/api/v1/workspaces/{ws_id}/threads/{other_ws_thread_id}"
        f"/turns/{completed_turn_id}/bookmark"
    )
    mismatched_thread_fb_url = (
        f"/api/v1/workspaces/{ws_id}/threads/{other_ws_thread_id}"
        f"/turns/{completed_turn_id}/feedback"
    )
    assert (
        await client.put(mismatched_thread_bm_url, json={"note": "IDOR"}, headers=h_a1)
    ).status_code == 404
    assert (await client.delete(mismatched_thread_bm_url, headers=h_a1)).status_code == 404
    assert (
        await client.put(mismatched_thread_fb_url, json={"rating": "GOOD"}, headers=h_a1)
    ).status_code == 404
    assert (await client.delete(mismatched_thread_fb_url, headers=h_a1)).status_code == 404

    # 3.4 Chuyên viên a2 không được phân công vào Workspace gọi API -> bị chặn 403 Forbidden
    assert (await client.put(bm_url, json={"note": "No access"}, headers=h_a2)).status_code == 403
    assert (await client.delete(bm_url, headers=h_a2)).status_code == 403
    assert (await client.put(fb_url, json={"rating": "GOOD"}, headers=h_a2)).status_code == 403
    assert (await client.delete(fb_url, headers=h_a2)).status_code == 403


async def test_health(client):
    assert (await client.get("/health")).json() == {"status": "ok"}
    assert "x-request-id" in (await client.get("/health")).headers
