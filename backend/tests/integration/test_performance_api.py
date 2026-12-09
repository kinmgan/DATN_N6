"""API trang Hiệu năng AI: /audit/performance/* và phản hồi theo thời gian (chỉ Admin)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest

import app.modules.registry  # noqa: F401  (đăng ký đủ model cho metadata)
from app.core.enums import (
    FeedbackReason,
    RatingEnum,
    RunStatus,
    SourceSystemStatus,
    TerminationReason,
    TurnStatus,
    UserRole,
)
from app.core.security import hash_password
from app.modules.audit.models import TurnMetrics
from app.modules.conversation.models import ConversationThread, InteractionTurn
from app.modules.conversation.models.feedback import Feedback
from app.modules.external_query.models import ExternalQueryRecord, ExternalSourceSystem
from app.modules.identity.models import User
from app.modules.investigation.models import InvestigationRun
from tests.workspace_seed import _seed

pytestmark = pytest.mark.integration

BASE = "/api/v1/audit"


@pytest.fixture
async def client(session):
    from app.run_api import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _login(client, session, role: UserRole) -> dict[str, str]:
    name = f"{role.value.lower()}_perf_{uuid.uuid4().hex[:4]}"
    session.add(
        User(username=name, email=f"{name}@b.vn", password_hash=hash_password("Passw0rd123"), role=role, is_active=True)
    )
    await session.commit()
    r = await client.post("/api/v1/auth/login", json={"username": name, "password": "Passw0rd123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def _add_turn(
    session,
    env,
    thread,
    *,
    total_ms: int,
    status: TurnStatus = TurnStatus.COMPLETED,
    termination: TerminationReason | None = TerminationReason.GOAL_REACHED,
    steps: int = 2,
    origin: str = "CHAT",
    model: str = "qwen/qwen3-14b",
    marks: tuple[int, int, int] | None = None,
    thinking_ms: int | None = None,
    generating_ms: int | None = None,
    tool_ms: int = 0,
    at: datetime | None = None,
) -> InteractionTurn:
    run = None
    if termination is not None:
        run = InvestigationRun(
            status=RunStatus.COMPLETED if status == TurnStatus.COMPLETED else RunStatus.FAILED,
            iteration_steps=steps,
            termination_reason=termination,
            model_name=model,
        )
        session.add(run)
        await session.flush()
    turn = InteractionTurn(
        thread_id=thread.thread_id,
        user_id=env.analyst_id,
        user_query=f"Câu hỏi {total_ms}",
        status=status,
        investigation_run_id=run.run_id if run else None,
    )
    session.add(turn)
    await session.flush()
    ttft, first, last = marks if marks else (None, None, None)
    session.add(
        TurnMetrics(
            turn_id=turn.turn_id,
            run_id=run.run_id if run else None,
            origin=origin,
            model_name=model,
            ttft_ms=ttft,
            first_text_ms=first,
            last_text_ms=last,
            total_ms=total_ms,
            thinking_ms=thinking_ms,
            generating_ms=generating_ms,
            tool_ms=tool_ms,
            created_at=at or datetime.now(UTC) - timedelta(hours=1),
        )
    )
    await session.flush()
    return turn


@pytest.fixture
async def seeded(session):
    env = await _seed(session)
    thread = ConversationThread(workspace_id=env.ws_id, title="t")
    session.add(thread)
    await session.flush()
    turns = []
    # 5 lượt chat hoàn thành: tổng 1..5 giây; 2 lượt đầu có đủ mốc (thinking lâu)
    for i, total in enumerate((1000, 2000, 3000, 4000, 5000)):
        marks = (200, 1500 + i * 100, 1900 + i * 100) if i < 2 else None
        turns.append(
            await _add_turn(
                session,
                env,
                thread,
                total_ms=total,
                marks=marks,
                thinking_ms=1400 if marks else None,
                generating_ms=400 if marks else None,
                tool_ms=100 if marks else 0,
            )
        )
    # 1 lượt lỗi (timeout) + 1 lượt của trang thẩm định (không được lẫn vào chat)
    failed = await _add_turn(
        session, env, thread, total_ms=9000, status=TurnStatus.FAILED, termination=TerminationReason.TIMEOUT
    )
    await _add_turn(session, env, thread, total_ms=99999, origin="APPRAISAL")
    cic = ExternalSourceSystem(system_name="CIC", system_code="CIC", status=SourceSystemStatus.HEALTHY)
    session.add(cic)
    await session.flush()
    for st in ("SUCCESS", "SUCCESS", "FAILED", "TIMEOUT"):
        session.add(
            ExternalQueryRecord(
                workspace_id=env.ws_id,
                external_source_system_id=cic.external_source_system_id,
                user_id=env.analyst_id,
                lookup_key="k",
                response_status=st,
                queried_at=datetime.now(UTC) - timedelta(hours=2),
            )
        )
    session.add(
        Feedback(
            user_id=env.analyst_id,
            turn_id=turns[0].turn_id,
            rating=RatingEnum.BAD,
            reasons=[FeedbackReason.WRONG_CITATION],
            comment="sai nguồn",
        )
    )
    await session.commit()
    return {"env": env, "turns": turns, "failed": failed}


async def test_summary_percentiles_status_and_origin_filter(client, session, seeded):
    h = await _login(client, session, UserRole.ADMIN)
    r = await client.get(f"{BASE}/performance/summary", headers=h)
    assert r.status_code == 200, r.text
    d = r.json()

    assert d["turns"] == 6  # 5 hoàn thành + 1 lỗi; lượt APPRAISAL bị loại theo mặc định
    assert d["total"]["p50"] == 3500.0  # median của 1000,2000,3000,4000,5000,9000
    assert d["total"]["p95"] == pytest.approx(8000.0)  # percentile_cont(0.95): 5000 + 0.75 * (9000 - 5000)
    assert d["total"]["count"] == 6
    # Chỉ 2 lượt có đủ mốc -> percentile của mốc chỉ tính trên 2 lượt, không tính NULL thành 0
    assert d["ttft"]["count"] == 2 and d["ttft"]["p50"] == 200.0
    assert d["first_text"]["p50"] == pytest.approx(1550.0)
    assert d["last_text"]["count"] == 2
    assert d["by_status"] == {"COMPLETED": 5, "FAILED": 1}
    assert d["error_rate"] == pytest.approx(16.7) and d["success_rate"] == pytest.approx(83.3)
    assert d["avg_steps"] == 2.0
    assert d["breakdown"]["thinking_ms"] == 1400.0 and d["diagnosis"] == "THINKING"

    all_origins = (await client.get(f"{BASE}/performance/summary?origin=ALL", headers=h)).json()
    assert all_origins["turns"] == 7
    appraisal = (await client.get(f"{BASE}/performance/summary?origin=APPRAISAL", headers=h)).json()
    assert appraisal["turns"] == 1 and appraisal["total"]["p50"] == 99999.0


async def test_summary_model_filter_and_models_list(client, session, seeded):
    h = await _login(client, session, UserRole.ADMIN)
    assert (await client.get(f"{BASE}/performance/models", headers=h)).json() == ["qwen/qwen3-14b"]
    other = (await client.get(f"{BASE}/performance/summary?models[]=khac", headers=h)).json()
    assert other["turns"] == 0 and other["total"]["p95"] is None and other["success_rate"] is None


async def test_timeseries_buckets(client, session, seeded):
    h = await _login(client, session, UserRole.ADMIN)
    r = await client.get(f"{BASE}/performance/timeseries?bucket=day", headers=h)
    assert r.status_code == 200
    d = r.json()
    assert d["bucket"] == "day"
    assert sum(p["turns"] for p in d["items"]) == 6
    assert sum(p["failed"] for p in d["items"]) == 1
    auto = (await client.get(f"{BASE}/performance/timeseries", headers=h)).json()
    assert auto["bucket"] == "day"  # khoảng mặc định 7 ngày > 48h
    since = (datetime.now(UTC) - timedelta(hours=5)).isoformat()
    hourly = await client.get(f"{BASE}/performance/timeseries", params={"since": since}, headers=h)
    assert hourly.json()["bucket"] == "hour"


async def test_errors_breakdown(client, session, seeded):
    h = await _login(client, session, UserRole.ADMIN)
    d = (await client.get(f"{BASE}/performance/errors", headers=h)).json()
    assert d["by_status"]["FAILED"] == 1
    reasons = {x["reason"]: x["count"] for x in d["by_termination"]}
    assert reasons == {"GOAL_REACHED": 5, "TIMEOUT": 1}
    assert sum(p["total"] for p in d["series"]) == 1 and d["series"][0]["by_reason"] == {"TIMEOUT": 1}
    [cic] = d["external_sources"]
    assert (cic["system_code"], cic["calls"], cic["failed"], cic["timeout"]) == ("CIC", 4, 1, 1)
    assert cic["error_rate"] == 50.0


async def test_turns_list_slowest_errors_and_detail(client, session, seeded):
    h = await _login(client, session, UserRole.ADMIN)
    slow = (await client.get(f"{BASE}/performance/turns?filter=slowest&limit=3", headers=h)).json()
    assert [t["total_ms"] for t in slow["items"]] == [9000, 5000, 4000] and slow["total"] == 6
    assert slow["items"][0]["status"] == "FAILED" and slow["items"][0]["termination_reason"] == "TIMEOUT"
    assert slow["items"][0]["langfuse_url"] is None  # Langfuse chưa cấu hình URL công khai

    errors = (await client.get(f"{BASE}/performance/turns?filter=errors", headers=h)).json()
    assert errors["total"] == 1 and errors["items"][0]["total_ms"] == 9000

    by_first = (await client.get(f"{BASE}/performance/turns?filter=all&sort=first_text_ms", headers=h)).json()
    assert by_first["items"][0]["first_text_ms"] == 1600  # NULL xếp cuối

    detail = (await client.get(f"{BASE}/performance/turns/{seeded['turns'][0].turn_id}", headers=h)).json()
    assert detail["thinking_ms"] == 1400 and detail["tool_ms"] == 100 and detail["user_query"] == "Câu hỏi 1000"
    assert [fb["comment"] for fb in detail["feedbacks"]] == ["sai nguồn"]
    assert (await client.get(f"{BASE}/performance/turns/{uuid.uuid4()}", headers=h)).status_code == 404


async def test_langfuse_link_only_when_enabled_and_url_set(client, session, seeded, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "langfuse_enabled", True)
    monkeypatch.setattr(get_settings(), "langfuse_public_url", "https://lf.example/")
    h = await _login(client, session, UserRole.ADMIN)
    item = (await client.get(f"{BASE}/performance/turns?limit=1", headers=h)).json()["items"][0]
    assert item["langfuse_url"] == f"https://lf.example/trace/{item['turn_id']}"


async def test_feedback_trend_list_and_ranged_summary(client, session, seeded):
    h = await _login(client, session, UserRole.ADMIN)
    trend = (await client.get(f"{BASE}/feedback-trend", headers=h)).json()
    assert sum(p["bad"] for p in trend["items"]) == 1 and sum(p["good"] for p in trend["items"]) == 0
    lst = (await client.get(f"{BASE}/feedback-list?rating=BAD", headers=h)).json()
    assert lst["total"] == 1 and lst["items"][0]["comment"] == "sai nguồn"
    assert lst["items"][0]["reasons"] == ["WRONG_CITATION"] and lst["items"][0]["run_id"] is not None
    assert (await client.get(f"{BASE}/feedback-list?rating=GOOD", headers=h)).json()["total"] == 0

    future = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    empty = (await client.get(f"{BASE}/feedback-summary", params={"since": future}, headers=h)).json()
    assert empty["total"] == 0
    assert (await client.get(f"{BASE}/feedback-summary", headers=h)).json()["bad_count"] == 1  # không lọc = toàn bộ


async def test_validation_and_permissions(client, session, seeded):
    admin = await _login(client, session, UserRole.ADMIN)
    bad = await client.get(
        f"{BASE}/performance/summary",
        params={"since": "2026-01-02T00:00:00Z", "until": "2026-01-01T00:00:00Z"},
        headers=admin,
    )
    assert bad.status_code == 400
    too_long = await client.get(f"{BASE}/performance/summary", params={"since": "2020-01-01T00:00:00Z"}, headers=admin)
    assert too_long.status_code == 400

    analyst = await _login(client, session, UserRole.ANALYST)
    for path in (
        "/performance/summary",
        "/performance/timeseries",
        "/performance/errors",
        "/performance/models",
        "/performance/turns",
        f"/performance/turns/{uuid.uuid4()}",
        "/feedback-trend",
        "/feedback-list",
    ):
        assert (await client.get(f"{BASE}{path}", headers=analyst)).status_code == 403, path
        assert (await client.get(f"{BASE}{path}")).status_code in (401, 403), path
