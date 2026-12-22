"""Luồng thẩm định trên CSDL thật: 4 giai đoạn có khóa, kết luận CIC, API /flow và /generate-pending,
vô hiệu hóa ô kết luận để mở khóa, lệnh apply-screening."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select

from app.core.enums import WorkspaceStatus
from app.modules.appraisal.defaults import SCREENING_FIELD_CODE
from app.modules.appraisal.models.template import AppraisalField, AppraisalPage, AppraisalSection
from app.modules.appraisal.services import flow, page_bootstrap
from app.modules.appraisal.services.template_service import AppraisalTemplateService
from app.modules.external_query.dtos.external_query import (
    DirectCicQueryOut,
    WorkspaceLatestExternalQueriesOut,
)
from app.modules.external_query.services.external_query_service import ExternalQueryService
from app.modules.workspace.models import Workspace
from tests.fakes.llm import FakeLLMGateway
from tests.integration.test_appraisal_generation import Env, _field, _generate, _seed
from tests.integration.test_appraisal_page_read import _headers
from tests.integration.test_appraisal_page_write import client  # noqa: F401 - fixture

pytestmark = pytest.mark.integration

BASE = "/api/v1/workspaces"


async def _seed_with_cic_stage(session, monkeypatch, risk_group: str) -> Env:
    """Hồ sơ của `_seed` (trang "Tài chính" = thẩm định chi tiết), thêm trang "Quan hệ tín dụng" (sàng lọc sơ bộ)
    có section "cic" mang nhóm nợ CIC."""
    env = await _seed(session, monkeypatch)
    finance = await session.get(
        AppraisalPage, (await session.get(AppraisalSection, env.sections["period"])).page_id
    )
    page = AppraisalPage(template_id=finance.template_id, title="Quan hệ tín dụng", position=0)
    finance.position = 1
    session.add(page)
    await session.flush()
    section = AppraisalSection(page_id=page.page_id, title="Tổng hợp CIC", layout="SINGLE", position=0)
    session.add(section)
    await session.flush()
    cic_field = _field(section.section_id, "nhom_no", "SYSTEM", "TEXT", 0, source_key="cic.risk_group")
    session.add(cic_field)
    await session.commit()
    env.sections["cic"] = section.section_id
    env.fields["nhom_no"] = cic_field.field_id
    env.cic_page_id = page.page_id  # type: ignore[attr-defined]

    async def _snapshots(self, workspace_id):
        return WorkspaceLatestExternalQueriesOut(
            workspace_id=workspace_id,
            cic=DirectCicQueryOut(
                record_id=uuid.uuid4(),
                workspace_id=workspace_id,
                lookup_key="mst",
                workspace_tax_code="mst",
                workspace_company_name="C",
                queried_at=datetime.now(UTC),
                response_status="SUCCESS",
                report={"risk_group": risk_group, "debts": [{"lender": "BIDV", "balance": "1.00"}]},
            ),
        )

    monkeypatch.setattr(ExternalQueryService, "get_latest_workspace_snapshots", _snapshots)
    return env


@pytest.fixture
def enqueue(monkeypatch):
    mock = AsyncMock()
    monkeypatch.setattr(flow, "enqueue_job_payload", mock)
    return mock


def _queued(mock: AsyncMock) -> list[uuid.UUID]:
    return [call.args[0].section_id for call in mock.await_args_list]


DETAIL_KEYS = ("period", "list", "system")


async def test_on_ready_enqueues_open_stages_then_unlocks_detail(session, monkeypatch, enqueue):
    env = await _seed_with_cic_stage(session, monkeypatch, "Nhóm 1")

    # Không có trang tiếp nhận: giai đoạn 1 đạt, giai đoạn 2 mở; giai đoạn 3 còn khóa
    assert await page_bootstrap.enqueue_appraisal_on_ready(env.ws_id) is True
    assert _queued(enqueue) == [env.sections["cic"]]

    enqueue.reset_mock()
    assert await _generate(env, "cic", FakeLLMGateway([])) == "done"
    assert await flow.advance_stages(env.ws_id) == [env.sections[k] for k in DETAIL_KEYS]
    assert all(call.args[0].job_key == "auto" for call in enqueue.await_args_list)


async def test_fail_locks_detail_until_verdict_field_is_disabled(client, session, monkeypatch, enqueue):  # noqa: F811
    env = await _seed_with_cic_stage(session, monkeypatch, "4")
    h = await _headers(client, session, env.analyst_id)
    assert await _generate(env, "cic", FakeLLMGateway([])) == "done"
    assert await flow.advance_stages(env.ws_id) == []

    r = await client.get(f"{BASE}/{env.ws_id}/appraisal/flow", headers=h)
    assert r.status_code == 200, r.text
    stages = r.json()["stages"]
    assert [(s["stage"], s["status"], s["locked"]) for s in stages] == [
        (1, "PASS", False),
        (2, "FAIL", False),
        (3, "PENDING", True),
        (4, "PASS", True),
    ]
    assert [(i["result"], i["overridden"]) for i in stages[1]["items"]] == [("FAIL", False)]
    assert stages[2]["total"] == 3 and stages[2]["done"] == 0

    # Giai đoạn khóa: không sinh tay được, cũng không có gì để "sinh mục còn thiếu"
    r = await client.post(
        f"{BASE}/{env.ws_id}/appraisal/sections/{env.sections['period']}/generate", headers=h
    )
    assert r.status_code == 409, r.text
    assert (await client.post(f"{BASE}/{env.ws_id}/appraisal/generate-pending", headers=h)).status_code == 409

    # Chuyên viên vô hiệu hóa ô nhóm nợ (AI/CIC sai) -> ô không được tính -> giai đoạn 2 đạt, giai đoạn 3 mở
    page = (await client.get(f"{BASE}/{env.ws_id}/appraisal/pages/{env.cic_page_id}", headers=h)).json()
    gen_id = page["sections"][str(env.sections["cic"])]["generation"]["generation_id"]
    body = {"reasons": ["OTHER"], "comment": "Đã tất toán nợ, CIC chưa cập nhật", "generation_id": gen_id}
    r = await client.post(
        f"{BASE}/{env.ws_id}/appraisal/fields/{env.fields['nhom_no']}/disable", json=body, headers=h
    )
    assert r.status_code == 200, r.text

    stages = (await client.get(f"{BASE}/{env.ws_id}/appraisal/flow", headers=h)).json()["stages"]
    assert (stages[1]["status"], stages[2]["locked"]) == ("PASS", False)
    assert stages[1]["items"][0]["overridden"] is True

    r = await client.post(f"{BASE}/{env.ws_id}/appraisal/generate-pending", headers=h)
    assert r.status_code == 202, r.text
    assert [uuid.UUID(x) for x in r.json()["accepted"]] == [env.sections[k] for k in DETAIL_KEYS]
    assert all(call.args[0].requested_by == env.analyst_id for call in enqueue.await_args_list)


async def test_missing_cic_needs_supplement_and_locks(client, session, monkeypatch, enqueue):  # noqa: F811
    env = await _seed_with_cic_stage(session, monkeypatch, "")
    h = await _headers(client, session, env.analyst_id)
    assert await _generate(env, "cic", FakeLLMGateway([])) == "done"
    assert await flow.advance_stages(env.ws_id) == []
    stages = (await client.get(f"{BASE}/{env.ws_id}/appraisal/flow", headers=h)).json()["stages"]
    assert (stages[1]["status"], stages[2]["locked"]) == ("NEEDS_SUPPLEMENT", True)


async def test_generate_pending_closed_workspace(client, session, monkeypatch, enqueue):  # noqa: F811
    env = await _seed_with_cic_stage(session, monkeypatch, "1")
    h = await _headers(client, session, env.analyst_id)
    ws = await session.get(Workspace, env.ws_id)
    ws.status = WorkspaceStatus.CLOSED
    await session.commit()
    r = await client.post(f"{BASE}/{env.ws_id}/appraisal/generate-pending", headers=h)
    assert r.status_code in (403, 404, 409), r.text
    assert (await client.get(f"{BASE}/{env.ws_id}/appraisal/flow", headers=h)).status_code == 200
    enqueue.assert_not_awaited()


async def test_apply_screening_defaults_is_idempotent(session):
    service = AppraisalTemplateService(session)
    tpl, _ = await service.seed_default_template()
    # Giả lập template đã seed trước khi có cổng: bỏ field sàng lọc và section ngành nghề
    tree = await service.get_detail(tpl.template_id)
    for page in tree.pages:
        for st in page.sections:
            if st.section.title == "Ngành nghề và chính sách":
                await service.delete_section(st.section.section_id)
                continue
            for f in st.fields:
                if f.code == SCREENING_FIELD_CODE:
                    await service.delete_field(f.field_id)
    await session.commit()

    changes = await service.apply_screening_defaults()
    await session.commit()
    assert len(changes) == 2
    assert await service.apply_screening_defaults() == []

    tree = await service.get_detail(tpl.template_id)
    legal = next(p for p in tree.pages if p.page.title == "Pháp lý")
    titles = [st.section.title for st in legal.sections if st.section.deleted_at is None]
    assert titles.index("Ngành nghề và chính sách") == titles.index("Đăng ký doanh nghiệp") + 1
    live_screening = (
        await session.scalars(
            select(AppraisalField).where(
                AppraisalField.code == SCREENING_FIELD_CODE, AppraisalField.deleted_at.is_(None)
            )
        )
    ).all()
    assert len(live_screening) >= 2
