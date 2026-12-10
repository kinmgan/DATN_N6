"""Kiểm tra bảng, ràng buộc và trigger của migration 0009 (trang thẩm định)."""

from __future__ import annotations

import subprocess
import sys

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.core.enums import FeedbackReason, UserRole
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
from app.modules.credit.models import Company, CreditApplication
from app.modules.identity.models import User
from app.modules.workspace.models import Workspace
from tests.conftest import BACKEND

pytestmark = pytest.mark.integration


async def _mk_workspace(session) -> tuple[User, Workspace]:
    user = User(username="a1", email="a1@x.vn", password_hash="h", role=UserRole.ANALYST)
    company = Company(company_name="ACME", tax_code="0100000001")
    session.add_all([user, company])
    await session.flush()
    app_ = CreditApplication(
        company_id=company.company_id, requested_amount=1000, loan_term_months=12, facility_type="vay món"
    )
    session.add(app_)
    await session.flush()
    ws = Workspace(credit_application_id=app_.application_id, title="WS")
    session.add(ws)
    await session.flush()
    return user, ws


async def _mk_section(session, layout: str = "PERIOD") -> tuple[AppraisalTemplate, AppraisalPage, AppraisalSection]:
    tpl = AppraisalTemplate(name="T")
    session.add(tpl)
    await session.flush()
    page = AppraisalPage(template_id=tpl.template_id, title="Tài chính", position=0)
    session.add(page)
    await session.flush()
    sec = AppraisalSection(page_id=page.page_id, title="KQKD (năm)", layout=layout, position=0)
    session.add(sec)
    await session.flush()
    return tpl, page, sec


def _field(sec: AppraisalSection, code: str, **kw) -> AppraisalField:
    base = dict(section_id=sec.section_id, code=code, name=code, source_type="EXTRACT", data_type="MONEY", position=0)
    base.update(kw)
    return AppraisalField(**base)


async def _expect_integrity_error(session, obj) -> None:
    async with session.begin_nested():
        session.add(obj)
        with pytest.raises(IntegrityError):
            await session.flush()


async def test_only_one_active_template_and_active_not_deleted(session):
    session.add(AppraisalTemplate(name="A", is_active=True))
    session.add_all([AppraisalTemplate(name="B"), AppraisalTemplate(name="C")])
    await session.flush()
    await _expect_integrity_error(session, AppraisalTemplate(name="D", is_active=True))
    session.add(AppraisalTemplate(name="E", deleted_at=sa.func.now()))  # xóa mềm template không kích hoạt: hợp lệ
    await session.flush()


async def test_active_template_cannot_be_soft_deleted(session):
    tpl = AppraisalTemplate(name="A", is_active=True)
    session.add(tpl)
    await session.flush()
    with pytest.raises(IntegrityError):
        await session.execute(
            sa.update(AppraisalTemplate).where(AppraisalTemplate.template_id == tpl.template_id).values(
                deleted_at=sa.func.now()
            )
        )


async def test_field_checks(session):
    _, page, sec = await _mk_section(session)
    session.add(_field(sec, "doanh_thu_thuan"))
    session.add(_field(sec, "nhan_xet", source_type="COMMENTARY", data_type="TEXT"))
    session.add(_field(sec, "von_dieu_le_los", source_type="SYSTEM", source_key="los.charter_capital", position=1))
    session.add(_field(sec, "hs_ros", source_type="FORMULA", formula_key="ros", data_type="PERCENT", position=2))
    session.add(_field(sec, "tinh_trang", data_type="CHOICE", options=["Có", "Thiếu"], position=3))
    await session.flush()

    bad = [
        _field(sec, "x1", source_type="SYSTEM"),  # SYSTEM thiếu source_key
        _field(sec, "x2", source_key="los.tax_code"),  # EXTRACT có source_key
        _field(sec, "x3", source_type="FORMULA"),  # FORMULA thiếu formula_key
        _field(sec, "x4", data_type="CHOICE"),  # CHOICE thiếu options
        _field(sec, "x5", options=["a"]),  # options cho kiểu không phải CHOICE
        _field(sec, "Doanh Thu"),  # mã sai định dạng
        _field(sec, "x6", source_type="OTHER"),
        _field(sec, "x7", data_type="OTHER"),
        _field(sec, "doanh_thu_thuan"),  # trùng mã trong section
        _field(sec, "nhan_xet_2", source_type="COMMENTARY", data_type="TEXT"),  # COMMENTARY thứ hai
        _field(sec, "x8", position=-1),
    ]
    for obj in bad:
        await _expect_integrity_error(session, obj)

    # Xóa mềm rồi thêm lại cùng mã: hợp lệ (là field khác)
    await session.execute(
        sa.update(AppraisalField)
        .where(AppraisalField.section_id == sec.section_id, AppraisalField.code == "doanh_thu_thuan")
        .values(deleted_at=sa.func.now())
    )
    session.add(_field(sec, "doanh_thu_thuan"))
    await session.flush()

    await _expect_integrity_error(session, AppraisalSection(page_id=page.page_id, title="x", layout="GRID", position=1))
    await _expect_integrity_error(
        session, AppraisalPage(template_id=page.template_id, title="x", position=1, show_condition="OTHER")
    )


async def test_template_hard_delete_cascades_until_referenced(session):
    user, ws = await _mk_workspace(session)
    tpl, _, sec = await _mk_section(session)
    field = _field(sec, "doanh_thu_thuan")
    session.add(field)
    await session.flush()

    # Chưa được tham chiếu: xóa thật template kéo theo page/section/field
    await session.execute(sa.delete(AppraisalTemplate).where(AppraisalTemplate.template_id == tpl.template_id))
    assert await session.scalar(sa.select(sa.func.count()).select_from(AppraisalField)) == 0

    tpl, _, sec = await _mk_section(session)
    session.add(AppraisalWorkspaceTemplate(workspace_id=ws.workspace_id, template_id=tpl.template_id))
    session.add(AppraisalGeneration(workspace_id=ws.workspace_id, section_id=sec.section_id, fields_used=[]))
    await session.flush()
    with pytest.raises(IntegrityError):
        await session.execute(sa.delete(AppraisalTemplate).where(AppraisalTemplate.template_id == tpl.template_id))


async def _seed_records(session):
    user, ws = await _mk_workspace(session)
    _, page, sec = await _mk_section(session)
    field = _field(sec, "doanh_thu_thuan")
    session.add(field)
    await session.flush()
    gen = AppraisalGeneration(
        workspace_id=ws.workspace_id,
        section_id=sec.section_id,
        fields_used=[{"field_id": str(field.field_id), "code": "doanh_thu_thuan"}],
    )
    session.add(gen)
    await session.flush()
    value = AppraisalFieldValue(
        generation_id=gen.generation_id, field_id=field.field_id, period="2019", value_number=16288678181
    )
    version = AppraisalPageVersion(
        workspace_id=ws.workspace_id, page_id=page.page_id, version_no=1, doc={"type": "doc", "content": []}
    )
    session.add_all([value, version])
    await session.flush()
    event = AppraisalBlockEvent(
        workspace_id=ws.workspace_id,
        page_id=page.page_id,
        block_id=str(sec.section_id),
        field_id=field.field_id,
        actor_type="USER",
        user_id=user.user_id,
        action="DISABLE",
        reasons=[FeedbackReason.CALCULATION_ERROR],
        comment="lệch tờ khai thuế",
    )
    session.add(event)
    await session.flush()
    return user, ws, page, sec, field, gen, value, version, event


async def test_records_defaults_and_checks(session):
    user, ws, page, sec, field, gen, value, version, event = await _seed_records(session)
    await session.refresh(gen)
    await session.refresh(value)
    await session.refresh(event)
    assert gen.system_flags == [] and value.flags == []
    assert int(value.value_number) == 16288678181
    assert event.reasons == [FeedbackReason.CALCULATION_ERROR]

    for period in ("2020-6T", "2020-Q2"):
        session.add(AppraisalFieldValue(generation_id=gen.generation_id, field_id=field.field_id, period=period))
    await session.flush()
    bad = [
        AppraisalFieldValue(generation_id=gen.generation_id, field_id=field.field_id, period="2019/2020"),
        AppraisalFieldValue(generation_id=gen.generation_id, field_id=field.field_id, period="2020-Q5"),
        AppraisalFieldValue(generation_id=gen.generation_id, field_id=field.field_id, row_index=-1),
        AppraisalPageVersion(workspace_id=ws.workspace_id, page_id=page.page_id, version_no=1, doc={}),  # trùng số
        AppraisalPageVersion(workspace_id=ws.workspace_id, page_id=page.page_id, version_no=0, doc={}),
        AppraisalBlockEvent(  # chuyên viên thao tác mà không có user_id
            workspace_id=ws.workspace_id, page_id=page.page_id, block_id="b1", actor_type="USER", action="EDIT"
        ),
        AppraisalBlockEvent(
            workspace_id=ws.workspace_id, page_id=page.page_id, block_id="b1", actor_type="AI", action="DELETE"
        ),
        AppraisalBlockEvent(
            workspace_id=ws.workspace_id, page_id=page.page_id, block_id="b1", actor_type="BOT", action="GENERATE"
        ),
    ]
    for obj in bad:
        await _expect_integrity_error(session, obj)


@pytest.mark.parametrize(
    "model",
    [AppraisalGeneration, AppraisalFieldValue, AppraisalPageVersion, AppraisalBlockEvent],
    ids=lambda m: m.__tablename__,
)
async def test_records_are_append_only(session, model):
    await _seed_records(session)
    await session.commit()
    pk = model.__mapper__.primary_key[0]
    for stmt in (sa.update(model).values({pk.name: pk}), sa.delete(model)):
        with pytest.raises(DBAPIError, match="append-only|permission denied"):
            await session.execute(stmt)
        await session.rollback()
    with pytest.raises(DBAPIError, match="append-only|permission denied"):
        await session.execute(sa.text(f"TRUNCATE {model.__tablename__} CASCADE"))
    await session.rollback()


def test_migration_downgrade_and_upgrade(migrated_db):
    """0009 xuống được về 0008 và lên lại head (chạy cuối cùng trên DB đã migrate)."""

    def alembic(*args: str) -> None:
        subprocess.run([sys.executable, "-m", "alembic", *args], cwd=BACKEND, check=True)

    alembic("downgrade", "0008")
    alembic("upgrade", "head")
