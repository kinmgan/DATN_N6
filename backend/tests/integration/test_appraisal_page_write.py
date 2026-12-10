"""API ghi của chuyên viên: lưu trang (gộp), sinh lại, làm mới, vô hiệu hóa, lịch sử."""

from __future__ import annotations

import copy
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.enums import AssignmentStatus, TurnStatus, UserRole, WorkspaceStatus
from app.core.security import hash_password
from app.modules.appraisal.models.records import AppraisalGeneration
from app.modules.appraisal.models.template import AppraisalSection
from app.modules.appraisal.services import page_write_service
from app.modules.conversation.models import InteractionTurn
from app.modules.conversation.services.intent_gate_service import IntentDecision, IntentGateService
from app.modules.identity.models import User
from app.modules.workspace.models import Workspace, WorkspaceAssignment
from tests.integration.test_appraisal_generation import Env, _generate, _script, _seed
from tests.integration.test_appraisal_page_read import _fields, _get_page, _headers, _page_id

pytestmark = pytest.mark.integration

BASE = "/api/v1/workspaces"


def para(block_id: str, text: str, *, hidden: bool = False) -> dict:
    return {
        "type": "paragraph",
        "attrs": {"blockId": block_id, "hidden": hidden, "conflict": None},
        "content": [{"type": "text", "text": text}],
    }


@pytest.fixture
async def client(session):
    import httpx

    from app.run_api import create_app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://test") as c:
        yield c


@pytest.fixture
def enqueued(monkeypatch):
    jobs: list = []

    async def fake_enqueue(payload, **kwargs):
        jobs.append(payload)

    monkeypatch.setattr(page_write_service, "enqueue_job_payload", fake_enqueue)
    return jobs


@pytest.fixture
def gate(monkeypatch):
    state = {"intent": "INVESTIGATE"}

    async def classify(self, **kwargs):
        return IntentDecision(intent=state["intent"], confidence=1.0, raw_output="x")

    monkeypatch.setattr(IntentGateService, "classify", classify)
    return state


async def _second_analyst(session, env: Env) -> uuid.UUID:
    tag = uuid.uuid4().hex[:6]
    user = User(
        username=f"b{tag}", email=f"b{tag}@b.vn", password_hash=hash_password("Passw0rd123"),
        role=UserRole.ANALYST, is_active=True,
    )
    session.add(user)
    await session.flush()
    admin_id = (
        await session.scalar(select(WorkspaceAssignment.admin_id).where(WorkspaceAssignment.workspace_id == env.ws_id))
    )
    session.add(
        WorkspaceAssignment(
            workspace_id=env.ws_id, admin_id=admin_id, analyst_id=user.user_id, status=AssignmentStatus.ASSIGNED
        )
    )
    await session.commit()
    return user.user_id


async def _put(client, env, headers, page_id, base_version_no, doc):
    return await client.put(
        f"{BASE}/{env.ws_id}/appraisal/pages/{page_id}",
        json={"base_version_no": base_version_no, "doc": doc},
        headers=headers,
    )


async def _history(client, env, headers, **params) -> list[dict]:
    r = await client.get(f"{BASE}/{env.ws_id}/appraisal/history", params=params, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


async def test_save_page_creates_version_events_and_noop_does_not_version(client, session, monkeypatch):
    env = await _seed(session, monkeypatch)
    h = await _headers(client, session, env.analyst_id)
    page_id = await _page_id(session, env, "period")
    page = await _get_page(client, env, h, page_id)

    # Không đổi gì -> không tạo phiên bản
    r = await _put(client, env, h, page_id, 1, page["doc"])
    assert r.status_code == 200 and r.json()["version_no"] == 1 and r.json()["changed_block_ids"] == []

    doc = copy.deepcopy(page["doc"])
    doc["content"].append(para("note-1", "Nhận định của tôi"))
    r = await _put(client, env, h, page_id, 1, doc)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["version_no"] == 2 and out["changed_block_ids"] == ["note-1"] and out["conflict_block_ids"] == []

    events = await _history(client, env, h, page_id=str(page_id))
    assert [(e["block_id"], e["action"], e["actor_type"]) for e in events] == [("note-1", "CREATE", "USER")]
    assert events[0]["content"]["content"][0]["text"] == "Nhận định của tôi" and events[0]["user_name"]
    assert await _history(client, env, h, block_id="khong-co") == []
    assert len(await _history(client, env, h, user_id=str(env.analyst_id), limit=1)) == 1

    page2 = await _get_page(client, env, h, page_id)
    assert page2["version_no"] == 2 and page2["doc"]["content"][-1]["attrs"]["blockId"] == "note-1"


async def test_two_analysts_conflict_hide_and_ai_block_protection(client, session, monkeypatch):
    env = await _seed(session, monkeypatch)
    other_id = await _second_analyst(session, env)
    ha = await _headers(client, session, env.analyst_id)
    hb = await _headers(client, session, other_id)
    page_id = await _page_id(session, env, "period")
    v1 = (await _get_page(client, env, ha, page_id))["doc"]
    ai_ids = [n["attrs"]["blockId"] for n in v1["content"]]

    # A thêm khối, lưu v2
    a_doc = copy.deepcopy(v1)
    a_doc["content"].append(para("n1", "A viết"))
    assert (await _put(client, env, ha, page_id, 1, a_doc)).json()["version_no"] == 2

    # B (đang ở v1) cũng thêm khối khác: giữ cả hai
    b_doc = copy.deepcopy(v1)
    b_doc["content"].append(para("n2", "B viết"))
    out = (await _put(client, env, hb, page_id, 1, b_doc)).json()
    assert out["version_no"] == 3
    assert [n["attrs"]["blockId"] for n in out["doc"]["content"]] == [*ai_ids, "n1", "n2"]

    # Cả hai sửa n1: người lưu sau (B) giữ bản của mình, gắn cờ xung đột chứa bản của A
    a_edit = copy.deepcopy(out["doc"])
    for n in a_edit["content"]:
        if n["attrs"]["blockId"] == "n1":
            n["content"][0]["text"] = "A sửa lần 2"
    assert (await _put(client, env, ha, page_id, 3, a_edit)).json()["version_no"] == 4
    b_edit = copy.deepcopy(out["doc"])
    for n in b_edit["content"]:
        if n["attrs"]["blockId"] == "n1":
            n["content"][0]["text"] = "B sửa n1"
    res = (await _put(client, env, hb, page_id, 3, b_edit)).json()
    assert res["version_no"] == 5 and res["conflict_block_ids"] == ["n1"]
    n1 = next(n for n in res["doc"]["content"] if n["attrs"]["blockId"] == "n1")
    assert n1["content"][0]["text"] == "B sửa n1"
    assert n1["attrs"]["conflict"]["content"]["content"][0]["text"] == "A sửa lần 2"
    assert n1["attrs"]["conflict"]["user_id"] == str(env.analyst_id) and n1["attrs"]["conflict"]["version_no"] == 4

    # B xử lý xung đột (bỏ thuộc tính conflict) -> sự kiện RESOLVE_CONFLICT
    resolved = copy.deepcopy(res["doc"])
    for n in resolved["content"]:
        if n["attrs"]["blockId"] == "n1":
            n["attrs"]["conflict"] = None
    r = await _put(client, env, hb, page_id, 5, resolved)
    assert r.json()["changed_block_ids"] == ["n1"] and r.json()["conflict_block_ids"] == []
    actions = [e["action"] for e in await _history(client, env, ha, block_id="n1")]
    assert actions[0] == "RESOLVE_CONFLICT" and "EDIT" in actions and "CREATE" in actions

    # Ẩn khối người dùng và ẩn khối AI: ghi HIDE
    hide = copy.deepcopy(r.json()["doc"])
    hide["content"][0]["attrs"]["hidden"] = True
    out = (await _put(client, env, ha, page_id, r.json()["version_no"], hide)).json()
    assert out["changed_block_ids"] == [ai_ids[0]]
    assert (await _history(client, env, ha, block_id=ai_ids[0]))[0]["action"] == "HIDE"

    # Khối AI của section còn hiệu lực bị client xóa -> server thêm lại
    stripped = copy.deepcopy(out["doc"])
    stripped["content"] = [n for n in stripped["content"] if n["attrs"]["blockId"] != ai_ids[1]]
    again = (await _put(client, env, ha, page_id, out["version_no"], stripped)).json()
    assert ai_ids[1] in [n["attrs"]["blockId"] for n in again["doc"]["content"]]


async def test_save_validation_and_section_removal(client, session, monkeypatch):
    env = await _seed(session, monkeypatch)
    h = await _headers(client, session, env.analyst_id)
    page_id = await _page_id(session, env, "period")
    page = await _get_page(client, env, h, page_id)

    bad = copy.deepcopy(page["doc"])
    bad["content"].append({"type": "image", "attrs": {"blockId": "img"}})
    assert (await _put(client, env, h, page_id, 1, bad)).status_code == 422
    no_id = copy.deepcopy(page["doc"])
    no_id["content"].append({"type": "paragraph", "content": []})
    assert (await _put(client, env, h, page_id, 1, no_id)).status_code == 422
    assert (await _put(client, env, h, page_id, 9, page["doc"])).status_code == 400
    forged = copy.deepcopy(page["doc"])
    forged["content"].append(
        {"type": "appraisalSection", "attrs": {"blockId": str(uuid.uuid4()), "sectionId": str(uuid.uuid4())}}
    )
    assert (await _put(client, env, h, page_id, 1, forged)).status_code == 422
    assert (await _put(client, env, h, uuid.uuid4(), 1, page["doc"])).status_code == 404

    # Section bị xóa khỏi template -> "Gỡ khỏi trang"
    removed_id = str(env.sections["system"])
    section = await session.get(AppraisalSection, env.sections["system"])
    section.deleted_at = datetime.now(UTC)
    await session.commit()
    page = await _get_page(client, env, h, page_id)
    mine = copy.deepcopy(page["doc"])
    mine["content"] = [n for n in mine["content"] if n["attrs"]["blockId"] != removed_id]
    out = (await _put(client, env, h, page_id, page["version_no"], mine)).json()
    assert removed_id not in [n["attrs"]["blockId"] for n in out["doc"]["content"]]
    assert (await _history(client, env, h, block_id=removed_id))[0]["action"] == "REMOVE_FROM_PAGE"


async def test_generate_endpoint_gate_conflict_and_closed(client, session, monkeypatch, enqueued, gate):
    env = await _seed(session, monkeypatch)
    h = await _headers(client, session, env.analyst_id)
    url = f"{BASE}/{env.ws_id}/appraisal/sections/{env.sections['period']}/generate"

    r = await client.post(url, json={"hint": "dùng BCTC kiểm toán"}, headers=h)
    assert r.status_code == 202, r.text
    job = enqueued[-1]
    assert (job.hint, job.requested_by, job.section_id) == ("dùng BCTC kiểm toán", env.analyst_id, env.sections["period"])

    await client.post(url, headers=h)  # không body: giữ chỉ dẫn cũ
    assert enqueued[-1].hint is None
    await client.post(url, json={"hint": ""}, headers=h)  # chuỗi rỗng: bỏ chỉ dẫn
    assert enqueued[-1].hint == ""

    gate["intent"] = "OUT_OF_SCOPE"
    n = len(enqueued)
    assert (await client.post(url, json={"hint": "thời tiết hôm nay"}, headers=h)).status_code == 422
    assert len(enqueued) == n
    gate["intent"] = "INVESTIGATE"

    assert (await client.post(f"{BASE}/{env.ws_id}/appraisal/sections/{uuid.uuid4()}/generate", headers=h)).status_code == 404

    # Đang sinh -> 409
    await _generate(env, "period", _script(env, _fields(env)))
    gen = (await session.scalars(select(AppraisalGeneration).where(AppraisalGeneration.section_id == env.sections["period"]))).one()
    turn = await session.get(InteractionTurn, gen.turn_id)
    turn.status = TurnStatus.PROCESSING
    await session.commit()
    assert (await client.post(url, json={}, headers=h)).status_code == 409
    turn.created_at = datetime.now(UTC) - timedelta(hours=3)  # treo quá hạn thì cho sinh lại
    await session.commit()
    assert (await client.post(url, json={}, headers=h)).status_code == 202

    ws = await session.get(Workspace, env.ws_id)
    ws.status = WorkspaceStatus.CLOSED
    await session.commit()
    assert (await client.post(url, json={}, headers=h)).status_code == 403


async def test_refresh_only_stale_sections_and_skips_generating(client, session, monkeypatch, enqueued):
    env = await _seed(session, monkeypatch)
    await _generate(env, "period", _script(env, _fields(env)))
    await _generate(env, "period", _script(env, _fields(env)), requested_by=env.analyst_id)  # có sẵn một bản DONE
    await _generate(env, "system", _script(env, None))
    h = await _headers(client, session, env.analyst_id)
    page_id = await _page_id(session, env, "period")

    r = await client.post(f"{BASE}/{env.ws_id}/appraisal/pages/{page_id}/refresh", headers=h)
    assert r.status_code == 202 and r.json() == {"accepted": [], "skipped": []}  # chưa có gì cũ

    from app.core.enums import DocumentProcessingStatus
    from app.modules.knowledge.models import DocumentContent
    from app.modules.workspace.models import SourceDocument

    ws = await session.get(Workspace, env.ws_id)
    content = DocumentContent(
        content_hash=uuid.uuid4().hex + uuid.uuid4().hex, mime_type="application/pdf", raw_storage_uri="s3://x",
        file_size_bytes=1, status=DocumentProcessingStatus.INDEXED,
    )
    session.add(content)
    await session.flush()
    session.add(
        SourceDocument(
            application_id=ws.credit_application_id, workspace_id=env.ws_id, content_id=content.content_id,
            doc_title="Mới", source_url="dms://moi2",
        )
    )
    gen = (await session.scalars(select(AppraisalGeneration).where(AppraisalGeneration.section_id == env.sections["system"]))).one()
    assert gen.turn_id is None
    await session.commit()

    r = await client.post(f"{BASE}/{env.ws_id}/appraisal/pages/{page_id}/refresh", headers=h)
    assert {uuid.UUID(x) for x in r.json()["accepted"]} == {env.sections["period"], env.sections["system"]}
    assert {j.section_id for j in enqueued} == {env.sections["period"], env.sections["system"]} and all(
        j.hint is None and j.requested_by == env.analyst_id for j in enqueued
    )

    # Section "period" đang sinh lại -> bỏ qua
    period_gen = (
        await session.scalars(
            select(AppraisalGeneration)
            .where(AppraisalGeneration.section_id == env.sections["period"])
            .order_by(AppraisalGeneration.created_at.desc())
        )
    ).first()
    turn = await session.get(InteractionTurn, period_gen.turn_id)
    turn.status = TurnStatus.PROCESSING
    await session.commit()
    enqueued.clear()
    r = await client.post(f"{BASE}/{env.ws_id}/appraisal/pages/{page_id}/refresh", headers=h)
    assert [uuid.UUID(x) for x in r.json()["skipped"]] == [env.sections["period"]]
    assert [j.section_id for j in enqueued] == [env.sections["system"]]


async def test_disable_enable_field_flow(client, session, monkeypatch):
    env = await _seed(session, monkeypatch)
    other_id = await _second_analyst(session, env)
    ha = await _headers(client, session, env.analyst_id)
    hb = await _headers(client, session, other_id)
    page_id = await _page_id(session, env, "period")
    await _generate(env, "period", _script(env, _fields(env)))
    fid = env.fields["doanh_thu_thuan"]
    url = f"{BASE}/{env.ws_id}/appraisal/fields/{fid}"

    assert (await client.post(f"{url}/disable", json={"reasons": [], "comment": "x"}, headers=ha)).status_code == 422
    assert (await client.post(f"{url}/disable", json={"reasons": ["OTHER"], "comment": " "}, headers=ha)).status_code == 422
    assert (await client.post(f"{url}/disable", json={"reasons": ["NOPE"], "comment": "x"}, headers=ha)).status_code == 422
    assert (await client.post(f"{url}/enable", headers=ha)).status_code == 409  # chưa bị vô hiệu hóa

    r = await client.post(
        f"{url}/disable", json={"reasons": ["CALCULATION_ERROR"], "comment": "lệch tờ khai thuế"}, headers=ha
    )
    assert r.status_code == 200, r.text
    assert r.json()["disabled"]["reasons"] == ["CALCULATION_ERROR"] and r.json()["disabled"]["by"] == str(env.analyst_id)
    assert (await client.post(f"{url}/disable", json={"reasons": ["OTHER"], "comment": "x"}, headers=hb)).status_code == 409

    # Chuyên viên khác thấy trạng thái trên trang và bật lại được
    period = (await _get_page(client, env, hb, page_id))["sections"][str(env.sections["period"])]
    assert next(f for f in period["fields"] if f["code"] == "doanh_thu_thuan")["disabled"]["comment"] == "lệch tờ khai thuế"
    r = await client.post(f"{url}/enable", json={"comment": "đã kiểm tra lại"}, headers=hb)
    assert r.status_code == 200 and r.json()["disabled"] is None

    events = await _history(client, env, ha, page_id=str(page_id))
    assert [e["action"] for e in events if e["field_id"] == str(fid)] == ["ENABLE", "DISABLE"]
    assert events[0]["user_id"] == str(other_id) and events[0]["block_id"] == str(env.sections["period"])

    # Field của hồ sơ/template khác -> 404; hồ sơ đóng -> ghi 403, đọc lịch sử vẫn được
    assert (await client.post(f"{BASE}/{env.ws_id}/appraisal/fields/{uuid.uuid4()}/disable",
                              json={"reasons": ["OTHER"], "comment": "x"}, headers=ha)).status_code == 404
    ws = await session.get(Workspace, env.ws_id)
    ws.status = WorkspaceStatus.CLOSED
    await session.commit()
    assert (await client.post(f"{url}/disable", json={"reasons": ["OTHER"], "comment": "x"}, headers=ha)).status_code == 403
    assert len(await _history(client, env, ha)) >= 2
