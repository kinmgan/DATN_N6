"""AI-03: chạy tiếp lượt điều tra bị lỗi / dừng / treo, trên PostgreSQL thật, Redis và LLM giả."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import (
    AssignmentStatus,
    DocumentProcessingStatus,
    RunStatus,
    TurnStatus,
    UserRole,
    WorkspaceStatus,
)
from app.core.exceptions import ConflictError, ForbiddenError
from app.core.security import hash_password
from app.infrastructure.database import session_scope
from app.modules.conversation.models import ConversationThread, InteractionTurn
from app.modules.conversation.services.conversation_service import ConversationService
from app.modules.credit.models import Company, CreditApplication
from app.modules.identity.models import User
from app.modules.investigation.agent import checkpoint, run_lock
from app.modules.investigation.models import InvestigationRun
from app.modules.investigation.services import investigation_service
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.knowledge.models import DocumentChunk, DocumentContent
from app.modules.workspace.models import Workspace, WorkspaceAssignment
from tests.fakes.llm import FakeLLMGateway
from tests.fakes.redis import FakeRedis

pytestmark = pytest.mark.integration


class _SearchTool(BaseTool):
    name = "search_documents"
    description = "stub"
    parameters: dict[str, Any] = {"type": "object", "properties": {}}

    def __init__(self, chunk_id: uuid.UUID) -> None:
        self.chunk_id = chunk_id
        self.calls = 0

    async def run(self, **kwargs: Any) -> ToolResult:
        self.calls += 1
        return ToolResult(
            content={"ok": True},
            sources=[
                {"chunk_id": str(self.chunk_id), "doc_title": "BCTC 2024", "quote": "Doanh thu 150 tỷ"},
                {"calculation": {"formula_name": "D/E", "expression": "a / b", "variables": {}, "result": 2}},
            ],
        )


@dataclass
class _Env:
    owner: User
    other: User
    workspace_id: uuid.UUID
    thread_id: uuid.UUID
    chunk_id: uuid.UUID
    tool: _SearchTool
    redis: FakeRedis


@pytest.fixture
async def env(session: AsyncSession, monkeypatch) -> _Env:
    users = [
        User(username=name, email=f"{name}@bank.vn", password_hash=hash_password("pw"), role=role)
        for name, role in (("adm_rs", UserRole.ADMIN), ("a1_rs", UserRole.ANALYST), ("a2_rs", UserRole.ANALYST))
    ]
    admin, owner, other = users
    company = Company(
        company_name="Công ty Resume",
        tax_code="0105550000",
        cif_code="CIF000555",
        legal_representative="Nguyễn Văn An",
        charter_capital=Decimal("1000000000"),
    )
    content = DocumentContent(
        content_hash=hashlib.sha256(b"resume-doc").hexdigest(),
        mime_type="application/pdf",
        raw_storage_uri="s3://test/raw/resume.pdf",
        file_size_bytes=10,
        page_count=1,
        status=DocumentProcessingStatus.INDEXED,
    )
    session.add_all([*users, company, content])
    await session.flush()
    application = CreditApplication(
        company_id=company.company_id,
        requested_amount=Decimal("1000000000"),
        loan_term_months=12,
        facility_type="Vay món",
    )
    chunk = DocumentChunk(
        content_id=content.content_id, chunk_text="Doanh thu 150 tỷ", page_number=1, paragraph_index=0
    )
    session.add_all([application, chunk])
    await session.flush()
    workspace = Workspace(
        credit_application_id=application.application_id,
        title="Hồ sơ resume",
        status=WorkspaceStatus.READY,
    )
    session.add(workspace)
    await session.flush()
    thread = ConversationThread(workspace_id=workspace.workspace_id, title="t")
    session.add_all(
        [
            thread,
            WorkspaceAssignment(
                workspace_id=workspace.workspace_id,
                admin_id=admin.user_id,
                analyst_id=owner.user_id,
                status=AssignmentStatus.ASSIGNED,
            ),
        ]
    )
    await session.commit()

    redis = FakeRedis()
    settings = SimpleNamespace(agent_checkpoint_ttl_seconds=600)
    for module in (checkpoint, run_lock):
        monkeypatch.setattr(module, "get_redis", lambda: redis)
        monkeypatch.setattr(module, "get_settings", lambda: settings)
    tool = _SearchTool(chunk.chunk_id)
    monkeypatch.setattr(investigation_service, "_init_default_tools", lambda *a, **k: [tool])
    return _Env(owner, other, workspace.workspace_id, thread.thread_id, chunk.chunk_id, tool, redis)


def _answer(chunk_id: uuid.UUID):
    return FakeLLMGateway.answer(
        json.dumps(
            {
                "final_answer": "Doanh thu 150 tỷ",
                "evidences": [
                    {
                        "extracted_content": "Doanh thu 150 tỷ",
                        "citations": [{"chunk_id": str(chunk_id), "quote_snippet": "Doanh thu 150 tỷ"}],
                    }
                ],
            },
            ensure_ascii=False,
        )
    )


_SEARCH_SEQ = iter(range(1_000_000))


def _search():
    # Mỗi lệnh một truy vấn khác: lệnh search trùng hệt không được chạy lại
    return FakeLLMGateway.tool_call("search_documents", query=f"doanh thu {next(_SEARCH_SEQ)}")


def _down():
    return FakeLLMGateway.stream_chunks([], error_after_chunk=RuntimeError("down"))


async def _failed_turn(env: _Env) -> uuid.UUID:
    """Lượt điều tra lỗi LLM sau 2 bước đã gọi tool."""
    service = ConversationService(llm=FakeLLMGateway([_search(), _search(), _down()]))
    events = [
        ev
        async for ev in service.stream_turn(
            env.workspace_id, env.thread_id, env.owner.user_id, "Doanh thu 2024?", force_intent="INVESTIGATE"
        )
    ]
    assert events[-1]["type"] == "error", events
    return uuid.UUID(events[0]["turn_id"])


def _resume(env: _Env, turn_id: uuid.UUID, *, llm=None, user: User | None = None):
    return ConversationService(llm=llm or FakeLLMGateway([_answer(env.chunk_id)])).resume_turn(
        env.workspace_id, env.thread_id, turn_id, (user or env.owner).user_id
    )


async def _load(turn_id: uuid.UUID) -> tuple[InteractionTurn, InvestigationRun]:
    async with session_scope() as s:
        turn = await s.get(InteractionTurn, turn_id)
        run = await s.get(InvestigationRun, turn.investigation_run_id)
        s.expunge_all()
        return turn, run


async def _can_resume(env: _Env, user: User | None = None) -> bool:
    async with session_scope() as s:
        detail = await ConversationService(s).get_thread_detail(
            env.workspace_id, env.thread_id, user_id=(user or env.owner).user_id
        )
    return detail.turns[-1].can_resume


async def test_resume_continues_the_same_turn_without_repeating_tools(env):
    turn_id = await _failed_turn(env)
    assert env.tool.calls == 2
    assert await _can_resume(env)
    assert not await _can_resume(env, env.other)

    llm = FakeLLMGateway([_answer(env.chunk_id)])
    events = [ev async for ev in _resume(env, turn_id, llm=llm)]

    assert [ev["type"] for ev in events[:2]] == ["turn_started", "run_started"]
    assert events[-1]["type"] == "final", events
    assert env.tool.calls == 2 and len(llm.calls) == 1
    assert sum(m["role"] == "tool" for m in llm.calls[0]["messages"]) == 2
    final = events[-1]["turn"]
    assert final["turn_id"] == str(turn_id) and final["iteration_steps"] == 3
    assert final["evidences"][0]["citations"][0]["chunk_id"] == str(env.chunk_id)
    turn, run = await _load(turn_id)
    assert (turn.status, turn.final_answer, run.status) == (
        TurnStatus.COMPLETED,
        "Doanh thu 150 tỷ",
        RunStatus.COMPLETED,
    )
    assert env.redis.data == {}  # checkpoint đã xoá, khoá đã nhả
    assert not await _can_resume(env)
    with pytest.raises(ConflictError):
        await anext(_resume(env, turn_id))


async def test_only_one_resume_runs_and_stopping_it_stays_resumable(env):
    turn_id = await _failed_turn(env)

    first = _resume(env, turn_id)
    assert (await anext(first))["type"] == "turn_started"
    assert (await _load(turn_id))[0].final_answer is None
    assert not await _can_resume(env)  # PROCESSING và còn khoá
    with pytest.raises(ConflictError):
        await anext(_resume(env, turn_id))

    await anext(first)  # run_started
    await first.aclose()  # người dùng bấm Dừng

    turn, run = await _load(turn_id)
    assert (turn.status, run.status) == (TurnStatus.CANCELED, RunStatus.CANCELED)
    assert not any(k.startswith("agent:lock:") for k in env.redis.data)
    assert await _can_resume(env)
    assert [ev async for ev in _resume(env, turn_id)][-1]["type"] == "final"


async def test_stuck_processing_turn_is_resumable_once_the_lock_is_gone(env):
    turn_id = await _failed_turn(env)
    turn, _ = await _load(turn_id)
    async with session_scope() as s:
        (await s.get(InteractionTurn, turn_id)).status = TurnStatus.PROCESSING
        (await s.get(InvestigationRun, turn.investigation_run_id)).status = RunStatus.RUNNING
    lock_key = f"agent:lock:{turn.investigation_run_id}"

    env.redis.data[lock_key] = "tien-trinh-khac"
    assert not await _can_resume(env)
    with pytest.raises(ConflictError):
        await anext(_resume(env, turn_id))

    del env.redis.data[lock_key]
    assert await _can_resume(env)
    stopped = await ConversationService().cancel_turn(
        env.workspace_id, env.thread_id, turn_id, user_id=env.owner.user_id
    )
    assert (stopped.status, stopped.can_resume) == (TurnStatus.CANCELED, True)
    assert [ev async for ev in _resume(env, turn_id)][-1]["type"] == "final"


async def test_resume_is_refused_for_other_users_old_turns_and_expired_checkpoints(env):
    turn_id = await _failed_turn(env)
    with pytest.raises(ForbiddenError):
        await anext(_resume(env, turn_id, user=env.other))

    saved = dict(env.redis.data)
    env.redis.data.clear()
    with pytest.raises(ConflictError, match="hết hạn"):
        await anext(_resume(env, turn_id))
    env.redis.data.update(saved)

    await _failed_turn(env)  # lượt mới chen sau
    with pytest.raises(ConflictError, match="cuối cùng"):
        await anext(_resume(env, turn_id))
    assert (await _load(turn_id))[0].status == TurnStatus.FAILED


async def test_resume_endpoint_maps_refusals_to_http_errors_and_streams(env, monkeypatch):
    from app.modules.conversation.services import conversation_service
    from app.run_api import create_app

    turn_id = await _failed_turn(env)
    monkeypatch.setattr(
        conversation_service, "get_llm_gateway", lambda: FakeLLMGateway([_answer(env.chunk_id)])
    )
    url = f"/api/v1/workspaces/{env.workspace_id}/threads/{env.thread_id}/turns/{turn_id}/resume/stream"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://t") as client:
        login = await client.post("/api/v1/auth/login", json={"username": "a1_rs", "password": "pw"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        ok = await client.post(url, headers=headers)
        again = await client.post(url, headers=headers)

    assert ok.status_code == 200 and "event: final" in ok.text, ok.text
    assert again.status_code == 409, again.text
