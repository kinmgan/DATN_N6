"""Luồng thẩm định trên CSDL thật: sinh theo pha, cổng sàng lọc CIC, API /flow và /continue, lệnh apply-screening."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select

from app.core.enums import WorkspaceStatus
from app.modules.appraisal.defaults import SCREENING_FIELD_CODE
from app.modules.appraisal.models.template import AppraisalField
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


async def _seed_with_cic_gate(session, monkeypatch, risk_group: str) -> Env:
    """Hồ sơ của `_seed`, thêm nhóm nợ CIC vào section "system" để nó thành section sàng lọc."""
    env = await _seed(session, monkeypatch)
    session.add(_field(env.sections["system"], "nhom_no", "SYSTEM", "TEXT", 2, source_key="cic.risk_group"))
    await session.commit()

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


async def test_on_ready_enqueues_screening_first_then_advances(session, monkeypatch, enqueue):
    env = await _seed_with_cic_gate(session, monkeypatch, "1")

    assert await page_bootstrap.enqueue_appraisal_on_ready(env.ws_id) is True
    assert _queued(enqueue) == [env.sections["system"]]

    enqueue.reset_mock()
    assert await _generate(env, "system", FakeLLMGateway([])) == "done"
    assert await flow.advance_phases(env.ws_id) == [env.sections["period"], env.sections["list"]]
    assert _queued(enqueue) == [env.sections["period"], env.sections["list"]]
    assert all(call.args[0].job_key == "auto" for call in enqueue.await_args_list)


async def test_flow_api_fail_blocks_and_continue_unblocks(client, session, monkeypatch, enqueue):  # noqa: F811
    env = await _seed_with_cic_gate(session, monkeypatch, "4")
    h = await _headers(client, session, env.analyst_id)
    assert await _generate(env, "system", FakeLLMGateway([])) == "done"

    assert await flow.advance_phases(env.ws_id) == []
    enqueue.assert_not_awaited()

    r = await client.get(f"{BASE}/{env.ws_id}/appraisal/flow", headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["screening"]["result"] == "FAIL"
    assert body["screening"]["blocked"] is True and body["screening"]["can_continue"] is True
    assert [i["result"] for i in body["screening"]["items"]] == ["FAIL"]
    assert [s["step"] for s in body["steps"]] == [1, 2, 3, 4, 5, 6]
    # Trang "Tài chính" của hồ sơ mẫu nằm ở bước 3 và chứa cả section sàng lọc lẫn section bị chặn
    assert body["steps"][2]["status"] == "PARTIAL"

    r = await client.post(f"{BASE}/{env.ws_id}/appraisal/continue", headers=h)
    assert r.status_code == 202, r.text
    assert set(r.json()["accepted"]) == {str(env.sections["period"]), str(env.sections["list"])}
    assert all(call.args[0].requested_by == env.analyst_id for call in enqueue.await_args_list)


async def test_continue_conflict_before_screening_and_closed_workspace(client, session, monkeypatch, enqueue):  # noqa: F811
    env = await _seed_with_cic_gate(session, monkeypatch, "4")
    h = await _headers(client, session, env.analyst_id)

    r = await client.post(f"{BASE}/{env.ws_id}/appraisal/continue", headers=h)
    assert r.status_code == 409, r.text

    ws = await session.get(Workspace, env.ws_id)
    ws.status = WorkspaceStatus.CLOSED
    await session.commit()
    r = await client.post(f"{BASE}/{env.ws_id}/appraisal/continue", headers=h)
    assert r.status_code in (403, 404, 409), r.text
    r = await client.get(f"{BASE}/{env.ws_id}/appraisal/flow", headers=h)
    assert r.status_code == 200, r.text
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
