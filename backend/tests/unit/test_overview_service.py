"""Test Overview phía chuyên viên (Phase 3): đọc/sinh, thread ẩn, hook READY, hồi quy stream_turn.

Phần cần Postgres dùng marker `integration` ở từng test (bị skip nếu không có TEST_DATABASE_URL);
phần stream_turn dùng mock như test_conversation.py.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from app.core.config import get_settings
from app.core.enums import AssignmentStatus, TurnStatus, UserRole, WorkspaceStatus
from app.core.exceptions import BadRequestError
from app.core.security import hash_password
from app.infrastructure.database import session_scope
from app.modules.conversation.models import ConversationThread, InteractionTurn
from app.modules.conversation.repositories.conversation_repository import (
    ConversationThreadRepository,
    InteractionTurnRepository,
)
from app.modules.credit.models import Company, CreditApplication
from app.modules.identity.models import User
from app.modules.overview.dtos.overview_admin import SectionCreate, TemplateCreate
from app.modules.overview.models import WorkspaceOverviewSection
from app.modules.overview.services import overview_service as ov
from app.modules.overview.services.overview_service import (
    OVERVIEW_THREAD_TITLE,
    OverviewService,
    enqueue_overview_on_ready,
    get_or_create_hidden_thread,
    run_generation,
)
from app.modules.overview.services.overview_template_service import OverviewTemplateService
from app.modules.workspace.models import Workspace, WorkspaceAssignment
from app.workers.schemas import GenerateOverviewPayload, TaskName

integ = pytest.mark.integration


# ── Fixtures / helpers ───────────────────────────────────────────────────────


class Env:
    """Dữ liệu nền: admin, analyst, workspace READY có phân công, template active với n section."""

    def __init__(self):
        self.admin_id: uuid.UUID
        self.analyst_id: uuid.UUID
        self.ws_id: uuid.UUID
        self.section_ids: list[uuid.UUID] = []


def _user(role: UserRole, name: str) -> User:
    return User(
        username=name,
        email=f"{name}@b.vn",
        password_hash=hash_password("Passw0rd123"),
        role=role,
        is_active=True,
    )


async def _seed(
    session,
    *,
    n_sections=2,
    with_template=True,
    with_assignment=True,
    ws_status=WorkspaceStatus.READY,
    assignment_status=AssignmentStatus.ASSIGNED,
) -> Env:
    env = Env()
    tag = uuid.uuid4().hex[:6]
    admin, analyst = _user(UserRole.ADMIN, f"ad{tag}"), _user(UserRole.ANALYST, f"an{tag}")
    company = Company(company_name="C", tax_code=uuid.uuid4().hex[:10], cif_code=uuid.uuid4().hex[:9])
    session.add_all([admin, analyst, company])
    await session.flush()
    app = CreditApplication(
        company_id=company.company_id, requested_amount=Decimal("1"), loan_term_months=1, facility_type="Vay"
    )
    session.add(app)
    await session.flush()
    ws = Workspace(credit_application_id=app.application_id, title="w", status=ws_status)
    session.add(ws)
    await session.flush()
    if with_assignment:
        session.add(
            WorkspaceAssignment(
                workspace_id=ws.workspace_id,
                admin_id=admin.user_id,
                analyst_id=analyst.user_id,
                status=assignment_status,
            )
        )
    env.admin_id, env.analyst_id, env.ws_id = admin.user_id, analyst.user_id, ws.workspace_id
    if with_template:
        svc = OverviewTemplateService(session)
        tpl = await svc.create_template(TemplateCreate(name=f"T{tag}"))
        for i in range(n_sections):
            sec = await svc.add_section(tpl.template_id, SectionCreate(title=f"S{i}", prompt=f"Q{i}"))
            env.section_ids.append(sec.section_id)
        await svc.activate_template(tpl.template_id)
    await session.commit()
    return env


class FakeConversation:
    """Thay ConversationService: tạo turn thật + gọi hook như stream_turn, không gọi LLM."""

    def __init__(self, *, fail: bool = False, answer: str = "Kết quả"):
        self.fail = fail
        self.answer = answer
        self.calls: list[dict] = []

    async def stream_turn(
        self, workspace_id, thread_id, user_id, query, *, force_intent=None, use_history=True,
        trace_metadata=None, on_turn_created=None,
    ):
        self.calls.append(
            {"query": query, "thread_id": thread_id, "user_id": user_id, "force_intent": force_intent,
             "use_history": use_history, "trace_metadata": trace_metadata}
        )
        async with session_scope() as s:
            turn = await InteractionTurnRepository(s).create(
                thread_id=thread_id, user_id=user_id, user_query=query, status=TurnStatus.PROCESSING
            )
            turn_id = turn.turn_id
            if on_turn_created is not None:
                await on_turn_created(s, turn_id)
        yield {"type": "turn_started", "turn_id": str(turn_id)}
        async with session_scope() as s:
            repo = InteractionTurnRepository(s)
            t = await repo.get_or_raise(turn_id)
            await repo.update(
                t,
                status=TurnStatus.FAILED if self.fail else TurnStatus.COMPLETED,
                final_answer=None if self.fail else self.answer,
            )
        yield {"type": "error", "message": "x"} if self.fail else {"type": "final"}


async def _count_rows(session, ws_id) -> int:
    from sqlalchemy import func, select

    return int(
        await session.scalar(
            select(func.count()).select_from(WorkspaceOverviewSection).where(WorkspaceOverviewSection.workspace_id == ws_id)
        )
    )


# ── DTO / schema / worker ────────────────────────────────────────────────────


def test_generate_payload_job_id_and_registration():
    from app.workers.arq_worker import WorkerSettings

    ws, uid = uuid.uuid4(), uuid.uuid4()
    p = GenerateOverviewPayload(workspace_id=ws, section_ids=[uuid.uuid4()], user_id=uid, job_key="auto")
    assert p.task_name == TaskName.GENERATE_OVERVIEW
    assert p.build_job_id() == f"overview:{ws}:auto"
    assert GenerateOverviewPayload(workspace_id=ws, section_ids=[], user_id=uid).build_job_id() is None
    assert GenerateOverviewPayload.model_validate(p.to_transport_dict()) == p
    assert "generate_overview" in {f.__name__ for f in WorkerSettings.functions}
    assert get_settings().overview_max_concurrency >= 1


# ── Đọc overview ─────────────────────────────────────────────────────────────


@integ
async def test_get_overview_without_active_template(session):
    env = await _seed(session, with_template=False)
    out = await OverviewService(session).get_overview(env.ws_id)
    assert out.has_active_template is False and out.sections == [] and out.needs_generation is False


@integ
async def test_get_overview_not_generated_needs_generation(session):
    env = await _seed(session)
    out = await OverviewService(session).get_overview(env.ws_id)
    assert out.has_active_template and out.needs_generation is True and out.is_generating is False
    assert [s.section_id for s in out.sections] == env.section_ids
    assert all(s.result is None for s in out.sections)


@integ
async def test_generate_creates_rows_then_update_returns_latest(session):
    env = await _seed(session)
    conv = FakeConversation(answer="v1")
    counts = await run_generation(env.ws_id, env.section_ids, env.analyst_id, conversation_service=conv)
    assert counts == {"done": 2, "failed": 0, "skipped": 0}
    assert await _count_rows(session, env.ws_id) == 2
    # cờ: luôn INVESTIGATE, không dùng lịch sử, metadata Langfuse origin=overview
    assert all(c["force_intent"] == "INVESTIGATE" and c["use_history"] is False for c in conv.calls)
    assert {c["trace_metadata"]["origin"] for c in conv.calls} == {"overview"}
    assert {c["trace_metadata"]["section_id"] for c in conv.calls} == {str(s) for s in env.section_ids}
    assert {c["thread_id"] for c in conv.calls} == {conv.calls[0]["thread_id"]}  # một thread ẩn duy nhất

    out = await OverviewService(session).get_overview(env.ws_id)
    assert out.needs_generation is False
    assert [s.result.answer for s in out.sections] == ["v1", "v1"]
    assert all(s.result.status == TurnStatus.COMPLETED and s.result.is_stale is False for s in out.sections)

    # cập nhật: dòng mới + turn mới, GET trả bản mới nhất, dòng cũ còn (lịch sử)
    await run_generation(env.ws_id, [env.section_ids[0]], env.analyst_id, conversation_service=FakeConversation(answer="v2"))
    session.expire_all()
    assert await _count_rows(session, env.ws_id) == 3
    out = await OverviewService(session).get_overview(env.ws_id)
    assert [s.result.answer for s in out.sections] == ["v2", "v1"]


@integ
async def test_failed_generation_marks_failed(session):
    env = await _seed(session, n_sections=1)
    counts = await run_generation(env.ws_id, env.section_ids, env.analyst_id, conversation_service=FakeConversation(fail=True))
    assert counts["failed"] == 1
    out = await OverviewService(session).get_overview(env.ws_id)
    assert out.sections[0].result.status == TurnStatus.FAILED


# ── Thread ẩn ────────────────────────────────────────────────────────────────


@integ
async def test_hidden_thread_not_in_thread_list(session):
    env = await _seed(session, n_sections=1)
    normal = ConversationThread(workspace_id=env.ws_id, title="Chat thường")
    session.add(normal)
    await session.commit()
    await run_generation(env.ws_id, env.section_ids, env.analyst_id, conversation_service=FakeConversation())
    session.expire_all()
    listed = await ConversationThreadRepository(session).list_by_workspace(env.ws_id)
    assert [t.title for t in listed] == ["Chat thường"]
    total = (await session.execute(__import__("sqlalchemy").select(ConversationThread))).scalars().all()
    assert len(total) == 2


@integ
async def test_concurrent_hidden_thread_creation_makes_one_thread(session):
    env = await _seed(session)

    async def _go():
        async with session_scope() as s:
            return await get_or_create_hidden_thread(s, env.ws_id)

    ids = await asyncio.gather(*(_go() for _ in range(4)))
    assert len(set(ids)) == 1
    session.expire_all()
    from sqlalchemy import func, select

    n = await session.scalar(
        select(func.count()).select_from(ConversationThread).where(ConversationThread.title == OVERVIEW_THREAD_TITLE)
    )
    assert n == 1


# ── Chặn chồng / turn treo ───────────────────────────────────────────────────


async def _put_processing(session, env, section_id, *, age_minutes: int):
    thread_id = await get_or_create_hidden_thread(session, env.ws_id)
    turn = InteractionTurn(
        thread_id=thread_id,
        user_id=env.analyst_id,
        user_query="q",
        status=TurnStatus.PROCESSING,
        created_at=datetime.now(UTC) - timedelta(minutes=age_minutes),
    )
    session.add(turn)
    await session.flush()
    session.add(WorkspaceOverviewSection(workspace_id=env.ws_id, section_id=section_id, turn_id=turn.turn_id))
    await session.commit()


@integ
async def test_generate_enqueues_and_skips_processing_section(session, monkeypatch):
    env = await _seed(session)
    enq = AsyncMock()
    monkeypatch.setattr(ov, "enqueue_job_payload", enq)
    await _put_processing(session, env, env.section_ids[0], age_minutes=1)

    res = await OverviewService(session).generate(env.analyst_id, env.ws_id, None)
    assert res.skipped_section_ids == [env.section_ids[0]]
    assert res.accepted_section_ids == [env.section_ids[1]]
    payload = enq.await_args.args[0]
    assert payload.user_id == env.analyst_id and payload.section_ids == [env.section_ids[1]]
    assert payload.build_job_id().startswith(f"overview:{env.ws_id}:manual:")

    enq.reset_mock()
    res = await OverviewService(session).generate(env.analyst_id, env.ws_id, [env.section_ids[0]])
    assert res.accepted_section_ids == [] and enq.await_count == 0  # tất cả đang chạy -> không enqueue

    out = await OverviewService(session).get_overview(env.ws_id)
    assert out.is_generating is True and out.needs_generation is False


@integ
async def test_generate_rejects_unknown_section_and_no_template(session, monkeypatch):
    monkeypatch.setattr(ov, "enqueue_job_payload", AsyncMock())
    env = await _seed(session)
    with pytest.raises(BadRequestError):
        await OverviewService(session).generate(env.analyst_id, env.ws_id, [uuid.uuid4()])
    env2 = await _seed(session, with_template=False)
    # template của env còn active, nên xóa trạng thái active để mô phỏng "chưa có template active"
    from sqlalchemy import update

    from app.modules.overview.models import OverviewTemplate

    await session.execute(update(OverviewTemplate).values(is_active=False))
    await session.commit()
    with pytest.raises(BadRequestError):
        await OverviewService(session).generate(env2.analyst_id, env2.ws_id, None)


@integ
async def test_stuck_processing_turn_shown_as_failed_and_allows_regenerate(session, monkeypatch):
    env = await _seed(session, n_sections=1)
    enq = AsyncMock()
    monkeypatch.setattr(ov, "enqueue_job_payload", enq)
    await _put_processing(session, env, env.section_ids[0], age_minutes=get_settings().overview_turn_stale_minutes + 5)

    out = await OverviewService(session).get_overview(env.ws_id)
    r = out.sections[0].result
    assert r.status == TurnStatus.FAILED and r.is_stuck is True and out.is_generating is False
    res = await OverviewService(session).generate(env.analyst_id, env.ws_id, None)
    assert res.accepted_section_ids == env.section_ids and enq.await_count == 1


@integ
async def test_run_generation_skips_section_being_processed(session):
    env = await _seed(session, n_sections=1)
    await _put_processing(session, env, env.section_ids[0], age_minutes=1)
    conv = FakeConversation()
    counts = await run_generation(env.ws_id, env.section_ids, env.analyst_id, conversation_service=conv)
    assert counts["skipped"] == 1 and conv.calls == []


# ── Hook READY (D9/D10) ──────────────────────────────────────────────────────


@integ
async def test_enqueue_on_ready_uses_assigned_analyst_and_is_not_repeated(session, monkeypatch):
    env = await _seed(session)
    enq = AsyncMock()
    monkeypatch.setattr(ov, "enqueue_job_payload", enq)
    assert await enqueue_overview_on_ready(env.ws_id) is True
    payload = enq.await_args.args[0]
    assert payload.user_id == env.analyst_id and payload.workspace_id == env.ws_id
    assert payload.section_ids == env.section_ids and payload.build_job_id() == f"overview:{env.ws_id}:auto"

    # đã có kết quả overview -> READY lặp lại không enqueue lần hai
    await run_generation(env.ws_id, env.section_ids, env.analyst_id, conversation_service=FakeConversation())
    enq.reset_mock()
    assert await enqueue_overview_on_ready(env.ws_id) is False and enq.await_count == 0


@integ
async def test_enqueue_on_ready_falls_back_to_admin_when_analyst_not_assigned(session, monkeypatch):
    env = await _seed(session, assignment_status=AssignmentStatus.REVOKED)
    enq = AsyncMock()
    monkeypatch.setattr(ov, "enqueue_job_payload", enq)
    assert await enqueue_overview_on_ready(env.ws_id) is True
    assert enq.await_args.args[0].user_id == env.admin_id


@integ
async def test_enqueue_on_ready_skips(session, monkeypatch):
    enq = AsyncMock()
    monkeypatch.setattr(ov, "enqueue_job_payload", enq)
    no_tpl = await _seed(session, with_template=False)
    assert await enqueue_overview_on_ready(no_tpl.ws_id) is False
    from sqlalchemy import update

    from app.modules.overview.models import OverviewTemplate

    no_assignee = await _seed(session, with_assignment=False)  # template của env này đang active
    assert await enqueue_overview_on_ready(no_assignee.ws_id) is False
    not_ready = await _seed(session, with_template=False, ws_status=WorkspaceStatus.CREATED)
    assert await enqueue_overview_on_ready(not_ready.ws_id) is False
    await session.execute(update(OverviewTemplate).values(is_active=False))
    await session.commit()
    assert enq.await_count == 0


@integ
async def test_enqueue_on_ready_swallows_enqueue_errors(session, monkeypatch):
    env = await _seed(session)
    monkeypatch.setattr(ov, "enqueue_job_payload", AsyncMock(side_effect=RuntimeError("redis down")))
    assert await enqueue_overview_on_ready(env.ws_id) is False  # không ném lỗi


# ── Gọi hook từ 3 chỗ CREATED -> READY ──────────────────────────────────────


async def test_sync_dms_calls_overview_hook_after_ready_and_survives_hook_error(monkeypatch):
    from tests.unit.test_external_source_cache_prefetch import _payload, _worker_env

    ws, _gw, _added, _s, _events, admin_id, _n = _worker_env(monkeypatch)
    from app.workers.tasks import sync_dms as sync_dms_module

    hook = AsyncMock()
    monkeypatch.setattr(sync_dms_module, "enqueue_appraisal_on_ready", hook)
    await sync_dms_module.sync_dms({}, _payload(ws, admin_id))
    assert ws.status == WorkspaceStatus.READY
    hook.assert_awaited_once_with(ws.workspace_id)

    # READY lặp lại (không còn CREATED -> READY) thì không gọi hook
    hook.reset_mock()
    await sync_dms_module.sync_dms({}, _payload(ws, admin_id))
    hook.assert_not_awaited()


async def test_sync_dms_not_broken_when_overview_enqueue_fails(monkeypatch):
    from tests.unit.test_external_source_cache_prefetch import _payload, _worker_env

    ws, _gw, _added, _s, events, admin_id, _n = _worker_env(monkeypatch)
    monkeypatch.setattr(
        "app.modules.appraisal.services.page_bootstrap.session_scope", MagicMock(side_effect=RuntimeError("db down"))
    )
    await __import__("app.workers.tasks.sync_dms", fromlist=["x"]).sync_dms({}, _payload(ws, admin_id))
    assert ws.status == WorkspaceStatus.READY
    assert any(e.get("type") == "workspace_ready" for e in events)


@integ
async def test_ingest_refresh_readiness_calls_overview_hook_once(session, monkeypatch):
    from app.core.enums import DocumentProcessingStatus
    from app.modules.knowledge.models import DocumentContent
    from app.modules.workspace.models import SourceDocument
    from app.workers.tasks import ingest_document as ing

    env = await _seed(session, with_template=False, ws_status=WorkspaceStatus.CREATED)
    ws = await session.get(Workspace, env.ws_id)
    content = DocumentContent(
        content_hash=uuid.uuid4().hex + uuid.uuid4().hex,
        mime_type="application/pdf",
        raw_storage_uri="s3://x",
        file_size_bytes=1,
        status=DocumentProcessingStatus.INDEXED,
    )
    session.add(content)
    await session.flush()
    content_id = content.content_id
    session.add(
        SourceDocument(
            application_id=ws.credit_application_id,
            workspace_id=env.ws_id,
            content_id=content_id,
            doc_title="d",
            source_url="dms://d",
        )
    )
    await session.commit()
    hook = AsyncMock()
    monkeypatch.setattr(ing, "enqueue_appraisal_on_ready", hook)
    monkeypatch.setattr(ing, "publish_workspace_event", AsyncMock())
    monkeypatch.setattr(ing, "set_workspace_sync_state", AsyncMock())

    await ing._refresh_workspace_readiness(content_id)
    hook.assert_awaited_once_with(env.ws_id)
    session.expire_all()
    assert (await session.get(Workspace, env.ws_id)).status == WorkspaceStatus.READY

    hook.reset_mock()
    await ing._refresh_workspace_readiness(content_id)  # đã READY
    hook.assert_not_awaited()


# ── API ──────────────────────────────────────────────────────────────────────


@pytest.fixture
async def client(session):
    from app.run_api import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _login(client, session, user_id) -> dict[str, str]:
    username = (await session.get(User, user_id)).username
    r = await client.post("/api/v1/auth/login", json={"username": username, "password": "Passw0rd123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@integ
async def test_api_overview_flow_and_permissions(client, session, monkeypatch):
    env = await _seed(session)
    enq = AsyncMock()
    monkeypatch.setattr(ov, "enqueue_job_payload", enq)
    analyst = await _login(client, session, env.analyst_id)
    url = f"/api/v1/workspaces/{env.ws_id}/overview"

    r = await client.get(url, headers=analyst)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["needs_generation"] is True and len(body["sections"]) == 2
    assert body["sections"][0]["result"] is None

    r = await client.post(f"{url}/generate", headers=analyst)
    assert r.status_code == 202, r.text
    assert len(r.json()["accepted_section_ids"]) == 2 and enq.await_count == 1
    r = await client.post(f"{url}/generate", json={"section_ids": [str(uuid.uuid4())]}, headers=analyst)
    assert r.status_code == 400

    # sinh xong: GET trả kết quả; thread ẩn không xuất hiện trong GET /threads
    await run_generation(env.ws_id, env.section_ids, env.analyst_id, conversation_service=FakeConversation(answer="Nội dung"))
    body = (await client.get(url, headers=analyst)).json()
    assert body["needs_generation"] is False and body["sections"][0]["result"]["answer"] == "Nội dung"
    assert (await client.get(f"/api/v1/workspaces/{env.ws_id}/threads", headers=analyst)).json() == []

    # chuyên viên không được phân công -> 403; admin -> 403; không token -> 401
    other = await _seed(session, with_template=False)
    other_h = await _login(client, session, other.analyst_id)
    assert (await client.get(url, headers=other_h)).status_code == 403
    assert (await client.post(f"{url}/generate", headers=other_h)).status_code == 403
    admin_h = await _login(client, session, env.admin_id)
    assert (await client.get(url, headers=admin_h)).status_code == 403
    assert (await client.get(url)).status_code == 401


# ── Hồi quy stream_turn ──────────────────────────────────────────────────────


def _patch_stream_env(monkeypatch):
    """Dựng môi trường giả cho stream_turn (giống test_conversation.py), trả (ws_id, thread_id, user_id, history_calls, hook_log)."""
    from contextlib import asynccontextmanager

    ws_id, thread_id, user_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    now = datetime.now(UTC)
    thread = ConversationThread(thread_id=thread_id, workspace_id=ws_id, title="t", created_at=now, updated_at=now)
    turns: dict[uuid.UUID, InteractionTurn] = {}
    history_calls: list[int] = []

    @asynccontextmanager
    async def fake_scope():
        yield AsyncMock()

    for mod in (
        "app.modules.conversation.services.conversation_service",
        "app.modules.investigation.services.investigation_service",
    ):
        monkeypatch.setattr(f"{mod}.session_scope", fake_scope)

    async def get_thread(self, tid, wid):
        return thread if (tid, wid) == (thread_id, ws_id) else None

    async def touch(self, tid):
        return None

    async def list_recent(self, tid, limit=6):
        history_calls.append(limit)
        return []

    async def create(self, **kw):
        t = InteractionTurn(
            turn_id=uuid.uuid4(), thread_id=kw["thread_id"], user_id=kw["user_id"], user_query=kw["user_query"],
            final_answer=kw.get("final_answer"), status=kw.get("status", TurnStatus.PROCESSING), created_at=datetime.now(UTC),
        )
        turns[t.turn_id] = t
        return t

    async def get(self, tid):
        return turns.get(tid)

    async def get_or_raise(self, tid):
        return turns[tid]

    async def update(self, obj, **values):
        for k, v in values.items():
            setattr(obj, k, v)
        return obj

    monkeypatch.setattr(ConversationThreadRepository, "get_by_id_and_workspace", get_thread)
    monkeypatch.setattr(ConversationThreadRepository, "touch", touch)
    monkeypatch.setattr(InteractionTurnRepository, "list_recent_completed_by_thread", list_recent)
    monkeypatch.setattr(InteractionTurnRepository, "create", create)
    monkeypatch.setattr(InteractionTurnRepository, "get", get)
    monkeypatch.setattr(InteractionTurnRepository, "get_or_raise", get_or_raise)
    monkeypatch.setattr(InteractionTurnRepository, "update", update)
    return ws_id, thread_id, user_id, history_calls


async def test_stream_turn_default_behaviour_unchanged(monkeypatch):
    """Không truyền cờ mới: vẫn chạy Intent Gate (có status + 1 LLM call), nạp lịch sử, không gọi hook."""
    from app.modules.conversation.services.conversation_service import ConversationService
    from tests.fakes import FakeLLMGateway

    ws_id, thread_id, user_id, history_calls = _patch_stream_env(monkeypatch)
    llm = FakeLLMGateway([FakeLLMGateway.answer("OUT_OF_SCOPE")])
    events = [ev async for ev in ConversationService(llm=llm).stream_turn(ws_id, thread_id, user_id, "Hôm nay mưa không?")]
    assert [e["type"] for e in events] == ["turn_started", "status", "intent_decided", "token", "final"]
    assert events[2]["intent"] == "OUT_OF_SCOPE" and len(llm.calls) == 1
    assert history_calls == [get_settings().intent_history_max_turns]


async def test_stream_turn_force_intent_skips_gate_and_no_history_and_hook(monkeypatch):
    from app.modules.conversation.services.conversation_service import ConversationService

    ws_id, thread_id, user_id, history_calls = _patch_stream_env(monkeypatch)
    gate = MagicMock()
    gate.classify = AsyncMock(side_effect=AssertionError("không được gọi Intent Gate"))
    inv_calls: dict = {}

    async def fake_exec(**kwargs):
        inv_calls.update(kwargs)
        yield {"type": "final", "turn": {}, "run_id": None, "termination": None}

    inv = MagicMock()
    inv.execute_step0_for_turn = lambda **kw: fake_exec(**kw)
    hook = AsyncMock()
    svc = ConversationService(intent_gate=gate, investigation_service=inv, llm=MagicMock())
    events = [
        ev
        async for ev in svc.stream_turn(
            ws_id, thread_id, user_id, "Câu hỏi overview",
            force_intent="INVESTIGATE", use_history=False,
            trace_metadata={"origin": "overview", "section_id": "s1"}, on_turn_created=hook,
        )
    ]
    assert [e["type"] for e in events] == ["turn_started", "intent_decided", "final"]
    assert events[1]["intent"] == "INVESTIGATE"
    gate.classify.assert_not_awaited()
    assert history_calls == []  # không nạp lịch sử
    hook.assert_awaited_once()
    assert inv_calls["query"] == "Câu hỏi overview" and inv_calls["base_messages"]
