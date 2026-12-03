"""Test quản lý template Overview (Admin): service + API /admin/overview-*.

Cần Postgres (TEST_DATABASE_URL) vì dựa vào unique partial index và FK thật.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

import httpx
import pytest
from pydantic import ValidationError

from app.core.enums import UserRole, WorkspaceStatus
from app.core.exceptions import BadRequestError, ConflictError
from app.core.security import hash_password
from app.modules.conversation.models import ConversationThread, InteractionTurn
from app.modules.credit.models import Company, CreditApplication
from app.modules.identity.models import User
from app.modules.overview.dtos.overview_admin import (
    SectionCreate,
    SectionUpdate,
    TemplateCreate,
    TemplateUpdate,
)
from app.modules.overview.models import OverviewTemplate, WorkspaceOverviewSection
from app.modules.overview.services.overview_template_service import OverviewTemplateService
from app.modules.workspace.models import Workspace

pytestmark = pytest.mark.integration

BASE = "/api/v1/admin"


def test_dto_validation():
    with pytest.raises(ValidationError):
        SectionCreate(title="x" * 201, prompt="p")
    with pytest.raises(ValidationError):
        SectionCreate(title="t", prompt="  ")
    with pytest.raises(ValidationError):
        SectionCreate(title="t", prompt="p" * 2001)
    with pytest.raises(ValidationError):
        SectionCreate(title="t", prompt="p", width="THIRD")
    with pytest.raises(ValidationError):
        TemplateCreate(name=" ")


async def _tpl_with_section(svc: OverviewTemplateService, name="T", n=1):
    tpl = await svc.create_template(TemplateCreate(name=name))
    secs = [await svc.add_section(tpl.template_id, SectionCreate(title=f"S{i}", prompt=f"Q{i}")) for i in range(n)]
    return tpl, secs


async def _make_result(session, section_id):
    user = User(
        username=f"u{uuid.uuid4().hex[:6]}",
        email=f"{uuid.uuid4().hex[:6]}@b.vn",
        password_hash="x",
        role=UserRole.ANALYST,
        is_active=True,
    )
    company = Company(company_name="C", tax_code=uuid.uuid4().hex[:10], cif_code=uuid.uuid4().hex[:9])
    session.add_all([user, company])
    await session.flush()
    app = CreditApplication(company_id=company.company_id, requested_amount=Decimal("1"), loan_term_months=1, facility_type="Vay món")
    session.add(app)
    await session.flush()
    ws = Workspace(credit_application_id=app.application_id, title="w", status=WorkspaceStatus.READY)
    session.add(ws)
    await session.flush()
    th = ConversationThread(workspace_id=ws.workspace_id, title="t")
    session.add(th)
    await session.flush()
    turn = InteractionTurn(thread_id=th.thread_id, user_id=user.user_id, user_query="q")
    session.add(turn)
    await session.flush()
    session.add(WorkspaceOverviewSection(workspace_id=ws.workspace_id, section_id=section_id, turn_id=turn.turn_id))
    await session.flush()


async def test_create_update_and_positions(session):
    svc = OverviewTemplateService(session)
    tpl, secs = await _tpl_with_section(svc, n=3)
    assert [s.position for s in secs] == [0, 1, 2]
    assert tpl.is_active is False
    tpl = await svc.update_template(tpl.template_id, TemplateUpdate(name="Mới", description="d"))
    assert tpl.name == "Mới" and tpl.description == "d"


async def test_reorder(session):
    svc = OverviewTemplateService(session)
    tpl, secs = await _tpl_with_section(svc, n=3)
    ids = [secs[2].section_id, secs[0].section_id, secs[1].section_id]
    out = await svc.reorder_sections(tpl.template_id, ids)
    assert [s.section_id for s in out] == ids
    _, listed = await svc.get_detail(tpl.template_id)
    assert [s.section_id for s in listed] == ids
    with pytest.raises(BadRequestError):
        await svc.reorder_sections(tpl.template_id, ids[:2])
    with pytest.raises(BadRequestError):
        await svc.reorder_sections(tpl.template_id, [ids[0], ids[0], ids[1]])


async def test_activate_only_one_active(session):
    svc = OverviewTemplateService(session)
    a, _ = await _tpl_with_section(svc, "A")
    b, _ = await _tpl_with_section(svc, "B")
    await svc.activate_template(a.template_id)
    await svc.activate_template(b.template_id)
    session.expire_all()
    rows = (await svc.list_templates())
    active = [t.name for t, _ in rows if t.is_active]
    assert active == ["B"]


async def test_cannot_activate_without_active_section(session):
    svc = OverviewTemplateService(session)
    empty = await svc.create_template(TemplateCreate(name="E"))
    with pytest.raises(BadRequestError):
        await svc.activate_template(empty.template_id)
    tpl, secs = await _tpl_with_section(svc)
    await svc.update_section(secs[0].section_id, SectionUpdate(is_active=False))
    with pytest.raises(BadRequestError):
        await svc.activate_template(tpl.template_id)


async def test_delete_blocked_when_results_exist(session):
    svc = OverviewTemplateService(session)
    tpl, secs = await _tpl_with_section(svc, n=2)
    await _make_result(session, secs[0].section_id)
    with pytest.raises(ConflictError):
        await svc.delete_section(secs[0].section_id)
    with pytest.raises(ConflictError):
        await svc.delete_template(tpl.template_id)
    await svc.delete_section(secs[1].section_id)  # section chưa có kết quả thì xóa được

    other, _ = await _tpl_with_section(svc, "O")
    await svc.delete_template(other.template_id)
    assert await svc.templates.get(other.template_id) is None


async def test_cannot_delete_active_template(session):
    svc = OverviewTemplateService(session)
    tpl, _ = await _tpl_with_section(svc)
    await svc.activate_template(tpl.template_id)
    with pytest.raises(ConflictError):
        await svc.delete_template(tpl.template_id)


# ── API ──────────────────────────────────────────────────────────────────────


@pytest.fixture
async def client(session):
    from app.run_api import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _login(client, session, role: UserRole) -> dict[str, str]:
    name = f"{role.value.lower()}_ov"
    session.add(
        User(username=name, email=f"{name}@b.vn", password_hash=hash_password("Passw0rd123"), role=role, is_active=True)
    )
    await session.commit()
    r = await client.post("/api/v1/auth/login", json={"username": name, "password": "Passw0rd123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def test_analyst_forbidden_on_admin_api(client, session):
    h = await _login(client, session, UserRole.ANALYST)
    fake = uuid.uuid4()
    calls = [
        ("get", f"{BASE}/overview-templates", None),
        ("post", f"{BASE}/overview-templates", {"name": "x"}),
        ("get", f"{BASE}/overview-templates/{fake}", None),
        ("patch", f"{BASE}/overview-templates/{fake}", {"name": "x"}),
        ("delete", f"{BASE}/overview-templates/{fake}", None),
        ("post", f"{BASE}/overview-templates/{fake}/activate", None),
        ("post", f"{BASE}/overview-templates/{fake}/sections", {"title": "t", "prompt": "p"}),
        ("put", f"{BASE}/overview-templates/{fake}/sections/order", {"section_ids": []}),
        ("patch", f"{BASE}/overview-sections/{fake}", {"title": "t"}),
        ("delete", f"{BASE}/overview-sections/{fake}", None),
    ]
    for method, url, body in calls:
        r = await client.request(method, url, json=body, headers=h)
        assert r.status_code == 403, (method, url, r.status_code)
    # không có token -> 401
    assert (await client.get(f"{BASE}/overview-templates")).status_code == 401


async def test_admin_api_flow(client, session):
    h = await _login(client, session, UserRole.ADMIN)
    r = await client.post(f"{BASE}/overview-templates", json={"name": "Mẫu 1", "description": "d"}, headers=h)
    assert r.status_code == 201, r.text
    tid = r.json()["template_id"]

    # chưa có section -> không kích hoạt được
    assert (await client.post(f"{BASE}/overview-templates/{tid}/activate", headers=h)).status_code == 400

    sids = []
    for i in range(2):
        r = await client.post(
            f"{BASE}/overview-templates/{tid}/sections",
            json={"title": f"S{i}", "prompt": "Q", "width": "HALF", "style": "WARNING", "icon": "user"},
            headers=h,
        )
        assert r.status_code == 201, r.text
        sids.append(r.json()["section_id"])
    assert (await client.post(f"{BASE}/overview-templates/{tid}/sections", json={"title": "t", "prompt": ""}, headers=h)).status_code == 422

    r = await client.put(f"{BASE}/overview-templates/{tid}/sections/order", json={"section_ids": sids[::-1]}, headers=h)
    assert r.status_code == 200 and [s["section_id"] for s in r.json()] == sids[::-1]

    r = await client.patch(f"{BASE}/overview-sections/{sids[0]}", json={"title": "Sửa", "style": "HIGHLIGHT"}, headers=h)
    assert r.status_code == 200 and r.json()["title"] == "Sửa" and r.json()["style"] == "HIGHLIGHT"

    r = await client.post(f"{BASE}/overview-templates/{tid}/activate", headers=h)
    assert r.status_code == 200 and r.json()["is_active"] is True and r.json()["section_count"] == 2

    r = await client.get(f"{BASE}/overview-templates/{tid}", headers=h)
    assert [s["section_id"] for s in r.json()["sections"]] == sids[::-1]

    lst = (await client.get(f"{BASE}/overview-templates", headers=h)).json()
    assert [t["is_active"] for t in lst] == [True]

    assert (await client.delete(f"{BASE}/overview-templates/{tid}", headers=h)).status_code == 409
    assert (await client.patch(f"{BASE}/overview-templates/{tid}", json={"name": "Đổi"}, headers=h)).json()["name"] == "Đổi"
    assert (await client.delete(f"{BASE}/overview-sections/{sids[1]}", headers=h)).status_code == 204
    assert (await client.get(f"{BASE}/overview-templates/{uuid.uuid4()}", headers=h)).status_code == 404

    session.expire_all()
    assert (await session.get(OverviewTemplate, uuid.UUID(tid))).is_active is True
