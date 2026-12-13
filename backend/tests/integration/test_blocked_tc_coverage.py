"""Kiểm thử tự động cho các TC đang Blocked trong bộ system test (UC-05, UC-08, UC-09, UC-10).

- TC_WC_029: IDOR thread của workspace khác.
- TC_FB_019: feedback/bookmark cô lập theo user dù cùng workspace.
- TC_QD_009 / TC_QD_018: CIC hoặc T24 lỗi -> 503 + audit TIMEOUT/FAILED, nguồn còn lại vẫn dùng được.
- TC_QD_010: ghi audit thất bại -> không trả dữ liệu CIC.
- TC_QD_032: top_k biên của tìm kiếm.
"""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import AssignmentStatus, TurnStatus
from app.core.exceptions import ExternalSourceError
from app.modules.conversation.models import ConversationThread, InteractionTurn
from app.modules.external_query.models import ExternalQueryRecord
from app.modules.external_query.services.external_query_service import ExternalQueryService
from app.modules.workspace.models import WorkspaceAssignment
from tests.integration.test_w9_analyst_api import _login, _seed_two_workspaces

pytestmark = pytest.mark.integration


@pytest.fixture
async def client(session: AsyncSession):
    from app.run_api import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        yield c


async def test_wc029_thread_of_other_workspace_is_not_reachable(client: httpx.AsyncClient, session: AsyncSession):
    env = await _seed_two_workspaces(session)
    thread = ConversationThread(workspace_id=env.ws_2.workspace_id, title="Luồng riêng của Sao Mai")
    session.add(thread)
    await session.commit()
    tid = thread.thread_id

    h_a1 = await _login(client, env.a1.username)

    # a1 được gán ws_1, dùng đường dẫn ws_1 để đọc thread của ws_2 -> 404 (không lộ sự tồn tại)
    r = await client.get(f"/api/v1/workspaces/{env.ws_1.workspace_id}/threads/{tid}", headers=h_a1)
    assert r.status_code == 404, r.text

    # a1 đọc thẳng workspace ws_2 (không được phân công) -> 403
    r = await client.get(f"/api/v1/workspaces/{env.ws_2.workspace_id}/threads/{tid}", headers=h_a1)
    assert r.status_code == 403, r.text

    # Chưa đăng nhập -> 401
    r = await client.get(f"/api/v1/workspaces/{env.ws_2.workspace_id}/threads/{tid}")
    assert r.status_code == 401, r.text


async def test_fb019_feedback_and_bookmark_isolated_between_users(client: httpx.AsyncClient, session: AsyncSession):
    env = await _seed_two_workspaces(session)
    # a2 cùng được phân công ws_1
    session.add(
        WorkspaceAssignment(
            workspace_id=env.ws_1.workspace_id,
            admin_id=env.admin.user_id,
            analyst_id=env.a2.user_id,
            status=AssignmentStatus.ASSIGNED,
        )
    )
    thread = ConversationThread(workspace_id=env.ws_1.workspace_id, title="Dòng tiền")
    session.add(thread)
    await session.flush()
    turn = InteractionTurn(
        thread_id=thread.thread_id,
        user_id=env.a1.user_id,
        user_query="Doanh thu 2025?",
        final_answer="120 tỷ đồng.",
        status=TurnStatus.COMPLETED,
    )
    session.add(turn)
    await session.commit()

    base = f"/api/v1/workspaces/{env.ws_1.workspace_id}/threads/{thread.thread_id}"
    h_a1 = await _login(client, env.a1.username)
    h_a2 = await _login(client, env.a2.username)

    r_fb = await client.put(f"{base}/turns/{turn.turn_id}/feedback", json={"rating": "GOOD"}, headers=h_a1)
    assert r_fb.status_code == 200, r_fb.text
    r_bm = await client.put(f"{base}/turns/{turn.turn_id}/bookmark", json={"note": "của a1"}, headers=h_a1)
    assert r_bm.status_code == 200, r_bm.text

    mine = (await client.get(base, headers=h_a1)).json()["turns"][0]
    assert mine["feedback"] is not None and mine["bookmark"] is not None

    theirs = (await client.get(base, headers=h_a2)).json()["turns"][0]
    assert theirs["feedback"] is None
    assert theirs["bookmark"] is None

    bms_a2 = await client.get(f"/api/v1/workspaces/{env.ws_1.workspace_id}/bookmarks", headers=h_a2)
    assert bms_a2.status_code == 200 and bms_a2.json() == []


async def _external_records(session: AsyncSession, system_code: str) -> list[tuple[str, object]]:
    """Trả (response_status, user_id) của các bản ghi audit theo hệ thống (CIF* -> T24, còn lại -> CIC)."""
    rows = await session.execute(
        select(
            ExternalQueryRecord.lookup_key,
            ExternalQueryRecord.response_status,
            ExternalQueryRecord.user_id,
        ).order_by(ExternalQueryRecord.queried_at.desc())
    )
    return [
        (status, user_id)
        for key, status, user_id in rows
        if ("T24" if key.startswith("CIF") else "CIC") == system_code
    ]


async def test_qd009_cic_timeout_is_audited_and_t24_still_works(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    env = await _seed_two_workspaces(session)
    h_a1 = await _login(client, env.a1.username)
    base = f"/api/v1/workspaces/{env.ws_1.workspace_id}/external-queries"

    async def _boom(self, tax_code):
        raise ExternalSourceError("CIC", "CIC timeout sau 10s")

    gateway_cls = type(ExternalQueryService(session).gateway.cic)
    monkeypatch.setattr(gateway_cls, "get_credit_report", _boom)

    r = await client.post(f"{base}/cic", json={"tax_code": None}, headers=h_a1)
    assert r.status_code == 503, r.text
    assert "credit_score" not in r.text

    recs = await _external_records(session, "CIC")
    assert len(recs) == 1
    assert recs[0] == ("TIMEOUT", env.a1.user_id)

    # T24 vẫn tra được (NFR-003)
    r_t24 = await client.post(f"{base}/t24", json={"cif_code": None}, headers=h_a1)
    assert r_t24.status_code == 200, r_t24.text


async def test_qd018_t24_down_is_audited_and_cic_still_works(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    env = await _seed_two_workspaces(session)
    h_a1 = await _login(client, env.a1.username)
    base = f"/api/v1/workspaces/{env.ws_1.workspace_id}/external-queries"

    async def _down(self, *args, **kwargs):
        raise ExternalSourceError("T24", "T24 không phản hồi")

    gateway_cls = type(ExternalQueryService(session).gateway.t24)
    monkeypatch.setattr(gateway_cls, "get_accounts", _down)

    r = await client.post(f"{base}/t24", json={"cif_code": None}, headers=h_a1)
    assert r.status_code == 503, r.text

    recs = await _external_records(session, "T24")
    assert len(recs) == 1
    assert recs[0][0] == "FAILED"

    r_cic = await client.post(f"{base}/cic", json={"tax_code": None}, headers=h_a1)
    assert r_cic.status_code == 200, r_cic.text


async def test_qd010_audit_write_failure_does_not_expose_cic_data(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    env = await _seed_two_workspaces(session)
    h_a1 = await _login(client, env.a1.username)
    base = f"/api/v1/workspaces/{env.ws_1.workspace_id}/external-queries"

    async def _audit_fail(self, **kwargs):
        raise RuntimeError("INSERT external_query_records thất bại")

    monkeypatch.setattr(ExternalQueryService, "_persist_snapshot", _audit_fail)

    transport = httpx.ASGITransport(app=client._transport.app, raise_app_exceptions=False)  # type: ignore[attr-defined]
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c2:
        r = await c2.post(f"{base}/cic", json={"tax_code": None}, headers=h_a1)
    assert r.status_code >= 400, r.text
    assert "credit_score" not in r.text
    assert "720" not in r.text


@pytest.mark.parametrize(("top_k", "expected"), [(0, 422), (-1, 422), (1, 200), (15, 200)])
async def test_qd032_top_k_bounds(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch, top_k: int, expected: int
):
    from tests.fakes import FakeEmbedder

    env = await _seed_two_workspaces(session)
    h_a1 = await _login(client, env.a1.username)
    monkeypatch.setattr("app.modules.workspace.services.workspace_service.get_embedder", lambda: FakeEmbedder(), raising=False)
    r = await client.get(
        f"/api/v1/workspaces/{env.ws_1.workspace_id}/documents/search",
        params={"q": "von gop", "top_k": top_k},
        headers=h_a1,
    )
    assert r.status_code == expected, r.text


async def test_wc032_thread_names_and_order_persist_across_relogin(client: httpx.AsyncClient, session: AsyncSession):
    """TC_WC_032: tên/thứ tự thread giữ nguyên sau khi đăng nhập lại (phiên mới)."""
    env = await _seed_two_workspaces(session)
    base = f"/api/v1/workspaces/{env.ws_1.workspace_id}/threads"
    h1 = await _login(client, env.a1.username)

    t_old = (await client.post(base, json={"title": "Luồng cũ"}, headers=h1)).json()["thread_id"]
    t_new = (await client.post(base, json={"title": "Luồng mới"}, headers=h1)).json()["thread_id"]
    r = await client.patch(f"{base}/{t_old}", json={"title": "Vốn điều lệ"}, headers=h1)
    assert r.status_code == 200, r.text

    before = [(t["thread_id"], t["title"]) for t in (await client.get(base, headers=h1)).json()]

    h2 = await _login(client, env.a1.username)  # phiên mới
    after = [(t["thread_id"], t["title"]) for t in (await client.get(base, headers=h2)).json()]

    assert after == before
    assert {tid for tid, _ in after} == {t_old, t_new}
    assert dict(after)[t_old] == "Vốn điều lệ"
    # Thread vừa đổi tên được "chạm" gần nhất nên đứng đầu (thứ tự theo updated_at giảm dần)
    assert after[0][0] == t_old


async def test_qd021_external_query_snapshot_persists_across_relogin(client: httpx.AsyncClient, session: AsyncSession):
    """TC_QD_021: kết quả tra CIC vẫn đọc lại được (không gọi nguồn ngoài) sau khi đăng nhập lại."""
    env = await _seed_two_workspaces(session)
    base = f"/api/v1/workspaces/{env.ws_1.workspace_id}/external-queries"
    h1 = await _login(client, env.a1.username)
    r = await client.post(f"{base}/cic", json={"tax_code": None}, headers=h1)
    assert r.status_code == 200, r.text
    record_id = r.json()["record_id"]

    h2 = await _login(client, env.a1.username)
    latest = await client.get(f"{base}/latest", headers=h2)
    assert latest.status_code == 200, latest.text
    cic = latest.json()["cic"]
    assert cic is not None and cic["record_id"] == record_id
    assert cic["is_cached"] is True
    detail = await client.get(f"{base}/{record_id}", headers=h2)
    assert detail.status_code == 200, detail.text
