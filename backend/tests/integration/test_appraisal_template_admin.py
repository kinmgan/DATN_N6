"""Integration test cho quản lý template thẩm định (service, seed CLI, API /admin/appraisal-*)."""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from decimal import Decimal

import httpx
import pytest

import app.modules.registry  # noqa: F401
from app.core.enums import FeedbackReason, UserRole, WorkspaceStatus
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.security import hash_password
from app.modules.appraisal.catalog import COMMENTARY_FIELD_CODE
from app.modules.appraisal.dtos.appraisal_admin import (
    FieldCreate,
    FieldUpdate,
    PageCreate,
    SectionCreate,
    SectionUpdate,
    TemplateCreate,
)
from app.modules.appraisal.enums import (
    AppraisalDataType,
    AppraisalLayout,
    AppraisalSourceType,
)
from app.modules.appraisal.models import (
    AppraisalBlockEvent,
    AppraisalField,
    AppraisalFieldValue,
    AppraisalGeneration,
    AppraisalPage,
    AppraisalPageVersion,
    AppraisalSection,
    AppraisalTemplate,
    AppraisalWorkspaceTemplate,
)
from app.modules.appraisal.services.template_service import AppraisalTemplateService
from app.modules.credit.models import Company, CreditApplication
from app.modules.identity.models import User
from app.modules.workspace.models import Workspace
from tests.conftest import BACKEND

pytestmark = pytest.mark.integration

BASE = "/api/v1/admin"


async def _mk_workspace(session) -> tuple[User, Workspace]:
    tag = uuid.uuid4().hex[:6]
    user = User(username=f"an_{tag}", email=f"an_{tag}@b.vn", password_hash="x", role=UserRole.ANALYST, is_active=True)
    company = Company(company_name="Cty A", tax_code=uuid.uuid4().hex[:10], cif_code=uuid.uuid4().hex[:9])
    session.add_all([user, company])
    await session.flush()
    app_ = CreditApplication(
        company_id=company.company_id, requested_amount=Decimal("1000"), loan_term_months=12, facility_type="Vay món"
    )
    session.add(app_)
    await session.flush()
    ws = Workspace(credit_application_id=app_.application_id, title="WS", status=WorkspaceStatus.READY)
    session.add(ws)
    await session.flush()
    return user, ws


# ── Seed & CLI ───────────────────────────────────────────────────────────────


async def test_seed_default_template_and_idempotency(session):
    svc = AppraisalTemplateService(session)
    tpl, created = await svc.seed_default_template()
    assert created is True
    assert tpl.is_active is True

    tree = await svc.get_detail(tpl.template_id)
    assert tree.page_count == 7
    assert tree.section_count == 23
    assert [p.page.position for p in tree.pages] == list(range(7))

    for p in tree.pages:
        assert [s.section.position for s in p.sections] == list(range(len(p.sections)))
        for s in p.sections:
            commentaries = [f for f in s.fields if f.source_type == AppraisalSourceType.COMMENTARY.value]
            assert len(commentaries) == 1
            assert commentaries[0].code == COMMENTARY_FIELD_CODE

    # Chạy lại seed -> idempotent, không tạo thêm
    tpl2, created2 = await svc.seed_default_template()
    assert created2 is False
    assert tpl2.template_id == tpl.template_id
    assert len(await svc.list_templates()) == 1


async def test_cli_seed_command(session):
    env = {**os.environ, "DATABASE_URL": os.environ["TEST_DATABASE_URL"]}
    r1 = subprocess.run(
        [sys.executable, "-m", "app.modules.appraisal.cli", "seed"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert "Đã tạo và kích hoạt" in r1.stdout

    r2 = subprocess.run(
        [sys.executable, "-m", "app.modules.appraisal.cli", "seed"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert "bỏ qua seed" in r2.stdout

    svc = AppraisalTemplateService(session)
    listed = await svc.list_templates()
    assert len(listed) == 1
    tpl, pc, sc = listed[0]
    assert tpl.is_active is True and pc == 7 and sc == 23


# ── COMMENTARY & ràng buộc LIST / source_key / formula_key / options ─────────


async def test_section_auto_commentary_and_protection(session):
    svc = AppraisalTemplateService(session)
    tpl = (await svc.create_template(TemplateCreate(name="T"))).template
    page = await svc.add_page(tpl.template_id, PageCreate(title="P1"))
    sec_tree = await svc.add_section(page.page_id, SectionCreate(title="S1", layout=AppraisalLayout.SINGLE))

    assert len(sec_tree.fields) == 1
    commentary = sec_tree.fields[0]
    assert commentary.source_type == AppraisalSourceType.COMMENTARY.value
    assert commentary.code == COMMENTARY_FIELD_CODE

    # Cấm thêm / sửa / xóa COMMENTARY
    with pytest.raises(BadRequestError):
        await svc.add_field(
            sec_tree.section.section_id,
            FieldCreate(code="nx2", name="NX2", source_type=AppraisalSourceType.COMMENTARY, data_type=AppraisalDataType.TEXT),
        )
    with pytest.raises(BadRequestError):
        await svc.update_field(commentary.field_id, FieldUpdate(name="Đổi tên"))
    with pytest.raises(BadRequestError):
        await svc.delete_field(commentary.field_id)


async def test_field_constraints_list_source_key_formula_choice(session):
    svc = AppraisalTemplateService(session)
    tpl = (await svc.create_template(TemplateCreate(name="T"))).template
    page = await svc.add_page(tpl.template_id, PageCreate(title="P"))
    sec_single = (await svc.add_section(page.page_id, SectionCreate(title="Single", layout=AppraisalLayout.SINGLE))).section
    sec_list = (await svc.add_section(page.page_id, SectionCreate(title="List", layout=AppraisalLayout.LIST))).section
    sec_period = (await svc.add_section(page.page_id, SectionCreate(title="Period", layout=AppraisalLayout.PERIOD))).section

    # LIST chỉ nhận key dạng LIST
    with pytest.raises(BadRequestError):
        await svc.add_field(
            sec_list.section_id,
            FieldCreate(
                code="ten", name="Tên", source_type=AppraisalSourceType.SYSTEM, data_type=AppraisalDataType.TEXT, source_key="los.company_name"
            ),
        )
    # SINGLE không nhận key dạng LIST
    with pytest.raises(BadRequestError):
        await svc.add_field(
            sec_single.section_id,
            FieldCreate(
                code="tctd", name="TCTD", source_type=AppraisalSourceType.SYSTEM, data_type=AppraisalDataType.TEXT, source_key="cic.debts.lender"
            ),
        )
    # PERIOD không nhận SYSTEM key
    with pytest.raises(BadRequestError):
        await svc.add_field(
            sec_period.section_id,
            FieldCreate(
                code="ten", name="Tên", source_type=AppraisalSourceType.SYSTEM, data_type=AppraisalDataType.TEXT, source_key="los.company_name"
            ),
        )
    # source_key lạ -> 400
    with pytest.raises(BadRequestError):
        await svc.add_field(
            sec_single.section_id,
            FieldCreate(
                code="x", name="X", source_type=AppraisalSourceType.SYSTEM, data_type=AppraisalDataType.TEXT, source_key="los.unknown"
            ),
        )
    # LIST: mọi field SYSTEM phải cùng danh sách gốc
    f_lender = await svc.add_field(
        sec_list.section_id,
        FieldCreate(
            code="tctd", name="TCTD", source_type=AppraisalSourceType.SYSTEM, data_type=AppraisalDataType.TEXT, source_key="cic.debts.lender"
        ),
    )
    await svc.add_field(
        sec_list.section_id,
        FieldCreate(
            code="du_no", name="Dư nợ", source_type=AppraisalSourceType.SYSTEM, data_type=AppraisalDataType.MONEY, source_key="cic.debts.balance"
        ),
    )
    with pytest.raises(BadRequestError):
        await svc.add_field(
            sec_list.section_id,
            FieldCreate(
                code="so_tk", name="Số TK", source_type=AppraisalSourceType.SYSTEM, data_type=AppraisalDataType.TEXT, source_key="t24.accounts.account_no"
            ),
        )
    # Không đổi layout section khi đang có SYSTEM field không tương thích
    with pytest.raises(BadRequestError):
        await svc.update_section(sec_list.section_id, SectionUpdate(layout=AppraisalLayout.SINGLE))

    # Trùng code trong cùng section -> 409
    with pytest.raises(ConflictError):
        await svc.add_field(
            sec_list.section_id,
            FieldCreate(code="tctd", name="Trùng", source_type=AppraisalSourceType.EXTRACT, data_type=AppraisalDataType.TEXT),
        )

    # FORMULA: key lạ hoặc kiểu chữ -> 400; hợp lệ -> OK
    with pytest.raises(BadRequestError):
        await svc.add_field(
            sec_period.section_id,
            FieldCreate(code="f1", name="F1", source_type=AppraisalSourceType.FORMULA, data_type=AppraisalDataType.PERCENT, formula_key="bad"),
        )
    with pytest.raises(BadRequestError):
        await svc.add_field(
            sec_period.section_id,
            FieldCreate(code="f1", name="F1", source_type=AppraisalSourceType.FORMULA, data_type=AppraisalDataType.TEXT, formula_key="ros"),
        )
    await svc.add_field(
        sec_period.section_id,
        FieldCreate(code="hs_ros", name="ROS", source_type=AppraisalSourceType.FORMULA, data_type=AppraisalDataType.PERCENT, formula_key="ros"),
    )

    # CHOICE: thiếu / rỗng / trùng options -> 400; non-CHOICE có options -> 400
    for bad_opts in (None, [], ["Có", " "], ["Có", "Có"]):
        with pytest.raises(BadRequestError):
            await svc.add_field(
                sec_single.section_id,
                FieldCreate(code="c1", name="C1", source_type=AppraisalSourceType.EXTRACT, data_type=AppraisalDataType.CHOICE, options=bad_opts),
            )
    with pytest.raises(BadRequestError):
        await svc.add_field(
            sec_single.section_id,
            FieldCreate(code="t1", name="T1", source_type=AppraisalSourceType.EXTRACT, data_type=AppraisalDataType.TEXT, options=["A"]),
        )
    f_choice = await svc.add_field(
        sec_single.section_id,
        FieldCreate(
            code="tinh_trang",
            name="Tình trạng",
            source_type=AppraisalSourceType.EXTRACT,
            data_type=AppraisalDataType.CHOICE,
            options=[" Có ", "Thiếu"],
        ),
    )
    assert f_choice.options == ["Có", "Thiếu"]

    # Đổi SYSTEM -> EXTRACT tự xóa source_key; đổi CHOICE -> TEXT tự xóa options
    updated_sys = await svc.update_field(f_lender.field_id, FieldUpdate(source_type=AppraisalSourceType.EXTRACT))
    assert updated_sys.source_type == AppraisalSourceType.EXTRACT.value and updated_sys.source_key is None
    updated_choice = await svc.update_field(f_choice.field_id, FieldUpdate(data_type=AppraisalDataType.TEXT))
    assert updated_choice.data_type == AppraisalDataType.TEXT.value and updated_choice.options is None


# ── Xóa mềm khi đã dùng / xóa thật khi chưa dùng ────────────────────────────


async def test_soft_delete_when_used_and_hard_delete_when_unused(session):
    svc = AppraisalTemplateService(session)
    user, ws = await _mk_workspace(session)

    tpl = (await svc.create_template(TemplateCreate(name="T1"))).template
    p_used = await svc.add_page(tpl.template_id, PageCreate(title="Trang dùng"))
    p_free = await svc.add_page(tpl.template_id, PageCreate(title="Trang trống"))
    s_used = (await svc.add_section(p_used.page_id, SectionCreate(title="Sec dùng", layout=AppraisalLayout.SINGLE))).section
    s_free = (await svc.add_section(p_used.page_id, SectionCreate(title="Sec trống", layout=AppraisalLayout.SINGLE))).section
    f_val = await svc.add_field(
        s_used.section_id,
        FieldCreate(code="dt", name="Doanh thu", source_type=AppraisalSourceType.EXTRACT, data_type=AppraisalDataType.MONEY),
    )
    f_evt = await svc.add_field(
        s_used.section_id,
        FieldCreate(code="ln", name="Lợi nhuận", source_type=AppraisalSourceType.EXTRACT, data_type=AppraisalDataType.MONEY),
    )
    f_free = await svc.add_field(
        s_used.section_id,
        FieldCreate(code="free", name="Trống", source_type=AppraisalSourceType.EXTRACT, data_type=AppraisalDataType.TEXT),
    )

    # Đánh dấu đã dùng ở bảng 5-9
    session.add(AppraisalWorkspaceTemplate(workspace_id=ws.workspace_id, template_id=tpl.template_id))
    gen = AppraisalGeneration(workspace_id=ws.workspace_id, section_id=s_used.section_id, fields_used=[])
    session.add(gen)
    await session.flush()
    session.add(AppraisalFieldValue(generation_id=gen.generation_id, field_id=f_val.field_id, value_number=100))
    session.add(
        AppraisalBlockEvent(
            workspace_id=ws.workspace_id,
            page_id=p_used.page_id,
            block_id=str(s_used.section_id),
            field_id=f_evt.field_id,
            actor_type="USER",
            user_id=user.user_id,
            action="DISABLE",
            reasons=[FeedbackReason.CALCULATION_ERROR],
            comment="sai",
        )
    )
    session.add(AppraisalPageVersion(workspace_id=ws.workspace_id, page_id=p_used.page_id, version_no=1, doc={"type": "doc", "content": []}))
    await session.flush()

    # Field chưa dùng -> xóa thật; field có value hoặc event -> xóa mềm
    await svc.delete_field(f_free.field_id)
    assert await session.get(AppraisalField, f_free.field_id) is None

    await svc.delete_field(f_val.field_id)
    await svc.delete_field(f_evt.field_id)
    db_f_val = await session.get(AppraisalField, f_val.field_id)
    db_f_evt = await session.get(AppraisalField, f_evt.field_id)
    assert db_f_val is not None and db_f_val.deleted_at is not None
    assert db_f_evt is not None and db_f_evt.deleted_at is not None

    # Xóa mềm rồi thêm lại cùng mã -> hợp lệ (ID khác)
    f_val_new = await svc.add_field(
        s_used.section_id,
        FieldCreate(code="dt", name="Doanh thu mới", source_type=AppraisalSourceType.EXTRACT, data_type=AppraisalDataType.MONEY),
    )
    assert f_val_new.field_id != f_val.field_id

    # Section chưa dùng -> xóa thật; section có generation -> xóa mềm
    await svc.delete_section(s_free.section_id)
    assert await session.get(AppraisalSection, s_free.section_id) is None
    await svc.delete_section(s_used.section_id)
    db_s_used = await session.get(AppraisalSection, s_used.section_id)
    assert db_s_used is not None and db_s_used.deleted_at is not None

    # Page chưa dùng -> xóa thật; page đã dùng -> xóa mềm
    await svc.delete_page(p_free.page_id)
    assert await session.get(AppraisalPage, p_free.page_id) is None
    await svc.delete_page(p_used.page_id)
    db_p_used = await session.get(AppraisalPage, p_used.page_id)
    assert db_p_used is not None and db_p_used.deleted_at is not None

    # Template đã dùng (không active) -> xóa mềm và ẩn khỏi danh sách Admin
    await svc.delete_template(tpl.template_id)
    db_tpl = await session.get(AppraisalTemplate, tpl.template_id)
    assert db_tpl is not None and db_tpl.deleted_at is not None
    assert await svc.list_templates() == []
    with pytest.raises(NotFoundError):
        await svc.get_detail(tpl.template_id)

    # Template chưa dùng -> xóa thật kéo theo cấp dưới
    tpl2 = (await svc.create_template(TemplateCreate(name="T2"))).template
    p2 = await svc.add_page(tpl2.template_id, PageCreate(title="P2"))
    await svc.add_section(p2.page_id, SectionCreate(title="S2", layout=AppraisalLayout.SINGLE))
    tpl2_id, p2_id = tpl2.template_id, p2.page_id
    await svc.delete_template(tpl2_id)
    session.expunge_all()
    assert await session.get(AppraisalTemplate, tpl2_id) is None
    assert await session.get(AppraisalPage, p2_id) is None


# ── Nhân bản sâu & thứ tự ────────────────────────────────────────────────────


async def test_clone_template_preserves_order_and_skips_deleted(session):
    svc = AppraisalTemplateService(session)
    src, _ = await svc.seed_default_template()

    # Đảo thứ tự 2 trang đầu của bản gốc
    src_tree = await svc.get_detail(src.template_id)
    page_ids = [p.page.page_id for p in src_tree.pages]
    reordered = [page_ids[1], page_ids[0], *page_ids[2:]]
    await svc.reorder_pages(src.template_id, reordered)

    # Nhân bản
    cloned = await svc.create_template(TemplateCreate(name="Bản sao 2026", clone_from=src.template_id))
    assert cloned.template.template_id != src.template_id
    assert cloned.template.is_active is False
    assert cloned.template.description == src.description
    assert cloned.page_count == 7
    assert cloned.section_count == 23

    # Khớp thứ tự trang, section, field và mọi ID đều mới
    src_after = await svc.get_detail(src.template_id)
    assert [p.page.title for p in cloned.pages] == [p.page.title for p in src_after.pages]
    assert [p.page.show_condition for p in cloned.pages] == [p.page.show_condition for p in src_after.pages]

    for cp, sp in zip(cloned.pages, src_after.pages, strict=True):
        assert cp.page.page_id != sp.page.page_id
        assert [s.section.title for s in cp.sections] == [s.section.title for s in sp.sections]
        for cs, ss in zip(cp.sections, sp.sections, strict=True):
            assert cs.section.section_id != ss.section.section_id
            assert [(f.code, f.source_type, f.data_type, f.options) for f in cs.fields] == [
                (f.code, f.source_type, f.data_type, f.options) for f in ss.fields
            ]
            assert {f.field_id for f in cs.fields}.isdisjoint({f.field_id for f in ss.fields})


# ── Kích hoạt & sắp xếp ──────────────────────────────────────────────────────


async def test_activate_and_reorder(session):
    svc = AppraisalTemplateService(session)
    empty = (await svc.create_template(TemplateCreate(name="Empty"))).template
    with pytest.raises(BadRequestError):
        await svc.activate_template(empty.template_id)

    t1, _ = await svc.seed_default_template()
    t2 = (await svc.create_template(TemplateCreate(name="T2", clone_from=t1.template_id))).template
    await svc.activate_template(t2.template_id)
    session.expire_all()
    listed = await svc.list_templates()
    assert [t.name for t, _, _ in listed if t.is_active] == ["T2"]

    # Không xóa được template đang kích hoạt
    with pytest.raises(ConflictError):
        await svc.delete_template(t2.template_id)

    # Sắp xếp field: gửi danh sách không có COMMENTARY vẫn hoạt động và giữ COMMENTARY ở cuối
    tree = await svc.get_detail(t2.template_id)
    sec = tree.pages[0].sections[0]
    regular_ids = [f.field_id for f in sec.fields if f.source_type != AppraisalSourceType.COMMENTARY.value]
    rev = regular_ids[::-1]
    out = await svc.reorder_fields(sec.section.section_id, rev)
    assert [f.field_id for f in out[:-1]] == rev
    assert out[-1].source_type == AppraisalSourceType.COMMENTARY.value

    # Sắp xếp thiếu / trùng -> 400
    with pytest.raises(BadRequestError):
        await svc.reorder_fields(sec.section.section_id, rev[:2])
    with pytest.raises(BadRequestError):
        await svc.reorder_fields(sec.section.section_id, [rev[0], rev[0], *rev[2:]])


# ── HTTP API & require_admin ─────────────────────────────────────────────────


@pytest.fixture
async def client(session):
    from app.run_api import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _login(client, session, role: UserRole) -> dict[str, str]:
    name = f"{role.value.lower()}_apr_{uuid.uuid4().hex[:4]}"
    session.add(
        User(username=name, email=f"{name}@b.vn", password_hash=hash_password("Passw0rd123"), role=role, is_active=True)
    )
    await session.commit()
    r = await client.post("/api/v1/auth/login", json={"username": name, "password": "Passw0rd123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def test_analyst_forbidden_and_unauthenticated_on_all_admin_endpoints(client, session):
    h = await _login(client, session, UserRole.ANALYST)
    fake = uuid.uuid4()
    calls = [
        ("get", f"{BASE}/appraisal-catalog", None),
        ("get", f"{BASE}/appraisal-templates", None),
        ("post", f"{BASE}/appraisal-templates", {"name": "x"}),
        ("get", f"{BASE}/appraisal-templates/{fake}", None),
        ("patch", f"{BASE}/appraisal-templates/{fake}", {"name": "x"}),
        ("delete", f"{BASE}/appraisal-templates/{fake}", None),
        ("post", f"{BASE}/appraisal-templates/{fake}/activate", None),
        ("post", f"{BASE}/appraisal-templates/{fake}/pages", {"title": "P"}),
        ("put", f"{BASE}/appraisal-templates/{fake}/pages/order", {"page_ids": []}),
        ("patch", f"{BASE}/appraisal-pages/{fake}", {"title": "P"}),
        ("delete", f"{BASE}/appraisal-pages/{fake}", None),
        ("post", f"{BASE}/appraisal-pages/{fake}/sections", {"title": "S", "layout": "SINGLE"}),
        ("put", f"{BASE}/appraisal-pages/{fake}/sections/order", {"section_ids": []}),
        ("patch", f"{BASE}/appraisal-sections/{fake}", {"title": "S"}),
        ("delete", f"{BASE}/appraisal-sections/{fake}", None),
        (
            "post",
            f"{BASE}/appraisal-sections/{fake}/fields",
            {"code": "a", "name": "A", "source_type": "EXTRACT", "data_type": "TEXT"},
        ),
        ("put", f"{BASE}/appraisal-sections/{fake}/fields/order", {"field_ids": []}),
        ("patch", f"{BASE}/appraisal-fields/{fake}", {"name": "A"}),
        ("delete", f"{BASE}/appraisal-fields/{fake}", None),
    ]
    for method, url, body in calls:
        r = await client.request(method, url, json=body, headers=h)
        assert r.status_code == 403, (method, url, r.status_code, r.text)
        r_unauth = await client.request(method, url, json=body)
        assert r_unauth.status_code == 401, (method, url, r_unauth.status_code)


async def test_admin_api_full_flow(client, session):
    h = await _login(client, session, UserRole.ADMIN)

    # 1. Catalog
    cat = await client.get(f"{BASE}/appraisal-catalog", headers=h)
    assert cat.status_code == 200
    assert len(cat.json()["source_keys"]) == 28
    assert len(cat.json()["formula_keys"]) == 16
    assert len(cat.json()["data_types"]) == 7

    # 2. Tạo template trống
    r = await client.post(f"{BASE}/appraisal-templates", json={"name": "Mẫu A", "description": "Mô tả"}, headers=h)
    assert r.status_code == 201, r.text
    tid = r.json()["template_id"]

    # Chưa có section -> không kích hoạt được
    assert (await client.post(f"{BASE}/appraisal-templates/{tid}/activate", headers=h)).status_code == 400

    # 3. Thêm 2 trang + sắp xếp + sửa
    p1 = (await client.post(f"{BASE}/appraisal-templates/{tid}/pages", json={"title": "Pháp lý"}, headers=h)).json()
    p2 = (
        await client.post(
            f"{BASE}/appraisal-templates/{tid}/pages",
            json={"title": "TSBĐ", "show_condition": "HAS_COLLATERAL"},
            headers=h,
        )
    ).json()
    assert p2["show_condition"] == "HAS_COLLATERAL"

    r = await client.put(
        f"{BASE}/appraisal-templates/{tid}/pages/order",
        json={"page_ids": [p2["page_id"], p1["page_id"]]},
        headers=h,
    )
    assert r.status_code == 200 and [p["page_id"] for p in r.json()] == [p2["page_id"], p1["page_id"]]

    r = await client.patch(f"{BASE}/appraisal-pages/{p2['page_id']}", json={"show_condition": None}, headers=h)
    assert r.status_code == 200 and r.json()["show_condition"] is None

    # 4. Thêm 2 section (mỗi section có sẵn field COMMENTARY) + sắp xếp + sửa
    s1 = (
        await client.post(
            f"{BASE}/appraisal-pages/{p1['page_id']}/sections",
            json={"title": "ĐKDN", "layout": "SINGLE", "instruction": "Đối chiếu LOS"},
            headers=h,
        )
    ).json()
    assert len(s1["fields"]) == 1 and s1["fields"][0]["source_type"] == "COMMENTARY"

    s2 = (
        await client.post(
            f"{BASE}/appraisal-pages/{p1['page_id']}/sections",
            json={"title": "Dư nợ TCTD", "layout": "LIST"},
            headers=h,
        )
    ).json()
    r = await client.put(
        f"{BASE}/appraisal-pages/{p1['page_id']}/sections/order",
        json={"section_ids": [s2["section_id"], s1["section_id"]]},
        headers=h,
    )
    assert r.status_code == 200 and [s["section_id"] for s in r.json()] == [s2["section_id"], s1["section_id"]]

    r = await client.patch(f"{BASE}/appraisal-sections/{s1['section_id']}", json={"title": "Đăng ký DN"}, headers=h)
    assert r.status_code == 200 and r.json()["title"] == "Đăng ký DN"

    # 5. Thêm field + ràng buộc + sắp xếp + sửa + xóa
    f1 = await client.post(
        f"{BASE}/appraisal-sections/{s2['section_id']}/fields",
        json={
            "code": "tctd",
            "name": "TCTD",
            "source_type": "SYSTEM",
            "data_type": "TEXT",
            "source_key": "cic.debts.lender",
        },
        headers=h,
    )
    assert f1.status_code == 201, f1.text
    f2 = await client.post(
        f"{BASE}/appraisal-sections/{s2['section_id']}/fields",
        json={
            "code": "du_no",
            "name": "Dư nợ",
            "source_type": "SYSTEM",
            "data_type": "MONEY",
            "source_key": "cic.debts.balance",
        },
        headers=h,
    )
    assert f2.status_code == 201, f2.text
    # Trộn list root -> 400
    bad_mix = await client.post(
        f"{BASE}/appraisal-sections/{s2['section_id']}/fields",
        json={
            "code": "stk",
            "name": "STK",
            "source_type": "SYSTEM",
            "data_type": "TEXT",
            "source_key": "t24.accounts.account_no",
        },
        headers=h,
    )
    assert bad_mix.status_code == 400
    # Mã sai định dạng -> 422
    bad_code = await client.post(
        f"{BASE}/appraisal-sections/{s2['section_id']}/fields",
        json={"code": "BAD CODE", "name": "Bad", "source_type": "EXTRACT", "data_type": "TEXT"},
        headers=h,
    )
    assert bad_code.status_code == 422

    r = await client.put(
        f"{BASE}/appraisal-sections/{s2['section_id']}/fields/order",
        json={"field_ids": [f2.json()["field_id"], f1.json()["field_id"]]},
        headers=h,
    )
    assert r.status_code == 200 and [f["code"] for f in r.json()[:2]] == ["du_no", "tctd"]

    r = await client.patch(f"{BASE}/appraisal-fields/{f1.json()['field_id']}", json={"name": "Ngân hàng"}, headers=h)
    assert r.status_code == 200 and r.json()["name"] == "Ngân hàng"

    # Cấm xóa COMMENTARY -> 400
    assert (await client.delete(f"{BASE}/appraisal-fields/{s1['fields'][0]['field_id']}", headers=h)).status_code == 400

    # 6. Kích hoạt + Nhân bản + Kiểm tra cây chi tiết
    act = await client.post(f"{BASE}/appraisal-templates/{tid}/activate", headers=h)
    assert act.status_code == 200 and act.json()["is_active"] is True
    assert act.json()["page_count"] == 2 and act.json()["section_count"] == 2

    cloned = await client.post(
        f"{BASE}/appraisal-templates", json={"name": "Mẫu B", "clone_from": tid}, headers=h
    )
    assert cloned.status_code == 201 and cloned.json()["is_active"] is False
    assert cloned.json()["page_count"] == 2 and cloned.json()["section_count"] == 2

    detail = await client.get(f"{BASE}/appraisal-templates/{tid}", headers=h)
    assert detail.status_code == 200 and len(detail.json()["pages"]) == 2

    # 7. Xóa template đang kích hoạt -> 409; xóa bản sao -> 204
    assert (await client.delete(f"{BASE}/appraisal-templates/{tid}", headers=h)).status_code == 409
    assert (await client.delete(f"{BASE}/appraisal-templates/{cloned.json()['template_id']}", headers=h)).status_code == 204
    assert (await client.get(f"{BASE}/appraisal-templates/{cloned.json()['template_id']}", headers=h)).status_code == 404
    assert (await client.patch(f"{BASE}/appraisal-templates/{tid}", json={"name": "Mẫu A sửa"}, headers=h)).json()["name"] == "Mẫu A sửa"

    # 8. Xóa field, section, page chưa dùng
    assert (await client.delete(f"{BASE}/appraisal-fields/{f2.json()['field_id']}", headers=h)).status_code == 204
    assert (await client.delete(f"{BASE}/appraisal-sections/{s2['section_id']}", headers=h)).status_code == 204
    assert (await client.delete(f"{BASE}/appraisal-pages/{p2['page_id']}", headers=h)).status_code == 204
