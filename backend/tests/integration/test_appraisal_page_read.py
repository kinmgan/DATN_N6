"""Đọc trang thẩm định: trạng thái section, nhãn, field FORMULA, vô hiệu hóa, hồ sơ đã đóng, quyền truy cập."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from app.core.enums import FeedbackReason, WorkspaceStatus
from app.modules.appraisal.models.records import AppraisalBlockEvent, AppraisalGeneration
from app.modules.appraisal.models.template import AppraisalField, AppraisalSection
from app.modules.conversation.models import InteractionTurn
from app.modules.identity.models import User
from app.modules.workspace.models import Workspace
from tests.integration.test_appraisal_generation import (
    Env,
    _cite,
    _generate,
    _script,
    _seed,
)

pytestmark = pytest.mark.integration

BASE = "/api/v1/workspaces"


def _fields(env: Env) -> list[dict]:
    return [
        {
            "code": "doanh_thu_thuan",
            "period": "2025",
            "value": 16288678181,
            "citations": _cite(env, "16.288.678.181"),
        },
        {
            "code": "doanh_thu_thuan",
            "period": "2024",
            "value": 10000000000,
            "citations": _cite(env, "16.288.678.181"),
        },
    ]


@pytest.fixture
async def client(session):
    from app.run_api import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _headers(client, session, user_id: uuid.UUID) -> dict[str, str]:
    from app.core.security import hash_password

    user = await session.get(User, user_id)
    user.password_hash = hash_password("Passw0rd123")
    await session.commit()
    r = await client.post("/api/v1/auth/login", json={"username": user.username, "password": "Passw0rd123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def _page_id(session, env: Env, key: str) -> uuid.UUID:
    section = await session.get(AppraisalSection, env.sections[key])
    return section.page_id


async def _get_page(client, env: Env, headers, page_id) -> dict:
    r = await client.get(f"{BASE}/{env.ws_id}/appraisal/pages/{page_id}", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


async def test_page_read_values_formula_labels_and_statuses(client, session, monkeypatch):
    env = await _seed(session, monkeypatch)
    assert await _generate(env, "period", _script(env, _fields(env))) == "done"
    assert await _generate(env, "system", _script(env, None)) == "done"
    headers = await _headers(client, session, env.analyst_id)
    page_id = await _page_id(session, env, "period")

    pages = (await client.get(f"{BASE}/{env.ws_id}/appraisal/pages", headers=headers)).json()
    assert [p["title"] for p in pages] == ["Tài chính"]  # trang TSBĐ bị ẩn vì hồ sơ không có TSBĐ
    assert pages[0]["sections_total"] == 3
    assert pages[0]["sections_by_status"] == {"DONE": 2, "NOT_GENERATED": 1}

    page = await _get_page(client, env, headers, page_id)
    assert page["version_no"] == 1 and page["read_only"] is False
    assert [n["attrs"]["sectionId"] for n in page["doc"]["content"]] == [
        str(env.sections[k]) for k in ("period", "list", "system")
    ]

    period = page["sections"][str(env.sections["period"])]
    assert period["status"] == "DONE" and period["periods"] == ["2024", "2025"]
    by_code = {f["code"]: f for f in period["fields"]}
    cells = {c["period"]: c for c in by_code["doanh_thu_thuan"]["cells"]}
    assert cells["2025"]["display"] == "16.288.678.181 đ"
    assert cells["2025"]["evidence"]["citations"][0]["doc_title"] == "BCTC"
    assert cells["2024"]["flags"] == ["SOURCE_MISMATCH"]
    # ros cần LNST: field không có trong template -> không tính được kèm lý do
    ros = {c["period"]: c for c in by_code["ros"]["cells"]}
    assert ros["2025"]["value_number"] is None and "Không tính được" in ros["2025"]["formula"]["reason"]
    # Nhận xét: evidence của ô không làm lệch danh sách nguồn của nhận xét
    assert period["commentary"]["answer"].startswith("Doanh thu ổn định")
    assert len(period["commentary"]["evidences"]) == 1 and len(period["section_evidences"]) == 3

    system = page["sections"][str(env.sections["system"])]
    amount = next(f for f in system["fields"] if f["code"] == "so_tien")["cells"][0]
    assert amount["display"] == "1.000.000.000 đ" and amount["system_source"]["group"] == "LOS"

    assert page["sections"][str(env.sections["list"])]["status"] == "NOT_GENERATED"
    assert period["generation"]["turn_id"] is not None and period["error"] is None


async def test_labels_stale_template_changed_removed_and_deleted_field(client, session, monkeypatch):
    env = await _seed(session, monkeypatch)
    await _generate(env, "period", _script(env, _fields(env)))
    headers = await _headers(client, session, env.analyst_id)
    page_id = await _page_id(session, env, "period")

    def labels(page):
        return page["sections"][str(env.sections["period"])]["labels"]

    assert labels(await _get_page(client, env, headers, page_id)) == []

    # Tài liệu mới đã xử lý xong -> "Đã cũ"
    from app.core.enums import DocumentProcessingStatus
    from app.modules.knowledge.models import DocumentContent
    from app.modules.workspace.models import SourceDocument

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
    session.add(
        SourceDocument(
            application_id=ws.credit_application_id,
            workspace_id=env.ws_id,
            content_id=content.content_id,
            doc_title="Mới",
            source_url="dms://moi",
        )
    )
    await session.commit()
    assert labels(await _get_page(client, env, headers, page_id)) == ["STALE"]

    # Sửa tên field -> "Template đã đổi"
    revenue = await session.get(AppraisalField, env.fields["doanh_thu_thuan"])
    revenue.name = "Doanh thu (đổi tên)"
    await session.commit()
    assert labels(await _get_page(client, env, headers, page_id)) == ["STALE", "TEMPLATE_CHANGED"]

    # Xóa mềm field -> field vẫn hiện, đánh dấu đã bỏ khỏi template
    revenue.deleted_at = datetime.now(UTC)
    await session.commit()
    period = (await _get_page(client, env, headers, page_id))["sections"][str(env.sections["period"])]
    old = next(f for f in period["fields"] if f["code"] == "doanh_thu_thuan")
    assert old["deleted"] is True and len(old["cells"]) == 2

    # Thêm field mới: tự thêm chỗ trống, không gắn thêm nhãn
    session.add(
        AppraisalField(
            section_id=env.sections["period"],
            code="loi_nhuan_sau_thue",
            name="LNST",
            source_type="EXTRACT",
            data_type="MONEY",
            position=9,
        )
    )
    section = await session.get(AppraisalSection, env.sections["system"])
    await session.commit()

    # Xóa mềm section -> vẫn hiện trong tài liệu, nhãn REMOVED_FROM_TEMPLATE
    section.deleted_at = datetime.now(UTC)
    await session.commit()
    page = await _get_page(client, env, headers, page_id)
    removed = page["sections"][str(env.sections["system"])]
    assert removed["deleted"] is True and removed["labels"] == ["REMOVED_FROM_TEMPLATE"]
    assert str(env.sections["system"]) in [n["attrs"]["sectionId"] for n in page["doc"]["content"]]


async def test_new_template_section_is_appended_to_doc(client, session, monkeypatch):
    env = await _seed(session, monkeypatch)
    headers = await _headers(client, session, env.analyst_id)
    page_id = await _page_id(session, env, "period")
    await _get_page(client, env, headers, page_id)  # tạo phiên bản 1

    new = AppraisalSection(page_id=page_id, title="Mới", layout="SINGLE", position=99)
    session.add(new)
    await session.commit()

    page = await _get_page(client, env, headers, page_id)
    assert page["version_no"] == 1
    assert [n["attrs"]["sectionId"] for n in page["doc"]["content"]][-1] == str(new.section_id)
    assert page["sections"][str(new.section_id)]["status"] == "NOT_GENERATED"


async def test_disable_state_formula_dependency_and_history_view(client, session, monkeypatch):
    env = await _seed(session, monkeypatch)
    await _generate(env, "period", _script(env, _fields(env)))
    headers = await _headers(client, session, env.analyst_id)
    page_id = await _page_id(session, env, "period")
    page_before = await _get_page(client, env, headers, page_id)
    generation_id = page_before["sections"][str(env.sections["period"])]["generation"]["generation_id"]

    def event(action: str, reasons=None, comment=None):
        return AppraisalBlockEvent(
            workspace_id=env.ws_id,
            page_id=page_id,
            block_id=str(env.sections["period"]),
            field_id=env.fields["doanh_thu_thuan"],
            actor_type="USER",
            user_id=env.analyst_id,
            action=action,
            reasons=reasons,
            comment=comment,
        )

    session.add(event("DISABLE", [FeedbackReason.CALCULATION_ERROR], "lệch tờ khai thuế"))
    await session.commit()
    period = (await _get_page(client, env, headers, page_id))["sections"][str(env.sections["period"])]
    field = next(f for f in period["fields"] if f["code"] == "doanh_thu_thuan")
    assert field["disabled"]["reasons"] == ["CALCULATION_ERROR"] and field["disabled"]["comment"] == "lệch tờ khai thuế"
    assert field["disabled"]["by"] == str(env.analyst_id) and field["disabled"]["by_name"]

    # Bật lại: sự kiện mới nhất thắng
    session.add(event("ENABLE"))
    await session.commit()
    period = (await _get_page(client, env, headers, page_id))["sections"][str(env.sections["period"])]
    assert next(f for f in period["fields"] if f["code"] == "doanh_thu_thuan")["disabled"] is None

    # Xem một lần sinh cụ thể (lịch sử)
    r = await client.get(f"{BASE}/{env.ws_id}/appraisal/generations/{generation_id}", headers=headers)
    assert r.status_code == 200 and r.json()["generation"]["generation_id"] == generation_id
    other = await client.get(f"{BASE}/{env.ws_id}/appraisal/generations/{uuid.uuid4()}", headers=headers)
    assert other.status_code == 404


async def test_failed_latest_generation_keeps_last_done_values(client, session, monkeypatch):
    env = await _seed(session, monkeypatch)
    await _generate(env, "period", _script(env, _fields(env)))
    # Lần sinh lại: fields sai định dạng -> GENERATION_FAILED, giữ bản cũ
    assert await _generate(env, "period", _script(env, None, repeat_answer=True), requested_by=env.analyst_id) == "failed"
    headers = await _headers(client, session, env.analyst_id)
    page_id = await _page_id(session, env, "period")

    period = (await _get_page(client, env, headers, page_id))["sections"][str(env.sections["period"])]
    assert period["status"] == "FAILED" and period["error"]
    revenue = next(f for f in period["fields"] if f["code"] == "doanh_thu_thuan")
    assert len(revenue["cells"]) == 2  # giá trị của lần DONE trước
    gens = (
        await session.scalars(
            select(AppraisalGeneration)
            .where(AppraisalGeneration.section_id == env.sections["period"])
            .order_by(AppraisalGeneration.created_at)
        )
    ).all()
    assert period["generation"]["generation_id"] == str(gens[0].generation_id)


async def test_generating_and_stuck_turn_status(client, session, monkeypatch):
    env = await _seed(session, monkeypatch)
    await _generate(env, "period", _script(env, _fields(env)))
    gen = (await session.scalars(select(AppraisalGeneration).where(AppraisalGeneration.section_id == env.sections["period"]))).one()
    turn = await session.get(InteractionTurn, gen.turn_id)
    headers = await _headers(client, session, env.analyst_id)
    page_id = await _page_id(session, env, "period")

    turn.status = "PROCESSING"
    await session.commit()
    period = (await _get_page(client, env, headers, page_id))["sections"][str(env.sections["period"])]
    assert period["status"] == "GENERATING"

    # Treo quá ngưỡng -> FAILED
    turn.created_at = datetime.now(UTC) - timedelta(hours=2)
    await session.commit()
    period = (await _get_page(client, env, headers, page_id))["sections"][str(env.sections["period"])]
    assert period["status"] == "FAILED" and "treo" in period["error"]


async def test_closed_workspace_is_readable_and_unassigned_user_is_forbidden(client, session, monkeypatch):
    env = await _seed(session, monkeypatch)
    await _generate(env, "period", _script(env, _fields(env)))
    headers = await _headers(client, session, env.analyst_id)
    page_id = await _page_id(session, env, "period")

    ws = await session.get(Workspace, env.ws_id)
    ws.status = WorkspaceStatus.CLOSED
    await session.commit()
    page = await _get_page(client, env, headers, page_id)
    assert page["read_only"] is True

    # Chuyên viên không được phân công -> 403; chưa đăng nhập -> 401
    from app.core.enums import UserRole
    from app.core.security import hash_password

    stranger = User(
        username=f"st{uuid.uuid4().hex[:6]}",
        email=f"st{uuid.uuid4().hex[:6]}@b.vn",
        password_hash=hash_password("Passw0rd123"),
        role=UserRole.ANALYST,
        is_active=True,
    )
    session.add(stranger)
    await session.commit()
    other = await _headers(client, session, stranger.user_id)
    for url in (f"{BASE}/{env.ws_id}/appraisal/pages", f"{BASE}/{env.ws_id}/appraisal/pages/{page_id}"):
        assert (await client.get(url, headers=other)).status_code == 403
        assert (await client.get(url)).status_code == 401
    assert (await client.get(f"{BASE}/{uuid.uuid4()}/appraisal/pages", headers=headers)).status_code == 404

    # Hồ sơ chưa READY: chuyên viên chưa đọc được
    ws.status = WorkspaceStatus.CREATED
    await session.commit()
    assert (await client.get(f"{BASE}/{env.ws_id}/appraisal/pages", headers=headers)).status_code == 403


async def test_run_termination_and_cic_flag_labels(client, session, monkeypatch):
    from app.core.enums import TerminationReason
    from app.modules.external_query.services.external_query_service import ExternalQueryService
    from app.modules.investigation.models import InvestigationRun

    env = await _seed(session, monkeypatch)
    original = ExternalQueryService.get_latest_workspace_snapshots

    async def _mismatch(self, workspace_id):
        out = await original(self, workspace_id)
        out.cic.identity_mismatch_warning = "CIC trả về doanh nghiệp khác"
        return out

    monkeypatch.setattr(ExternalQueryService, "get_latest_workspace_snapshots", _mismatch)
    await _generate(env, "period", _script(env, _fields(env)))
    await _generate(env, "list", _script(env, []))
    headers = await _headers(client, session, env.analyst_id)
    page_id = await _page_id(session, env, "period")

    gen = (await session.scalars(select(AppraisalGeneration).where(AppraisalGeneration.section_id == env.sections["period"]))).one()
    run_id = (await session.get(InteractionTurn, gen.turn_id)).investigation_run_id
    run = await session.get(InvestigationRun, run_id)
    run.termination_reason = TerminationReason.INSUFFICIENT_EVIDENCE
    await session.commit()
    page = await _get_page(client, env, headers, page_id)
    assert page["sections"][str(env.sections["period"])]["labels"] == ["INSUFFICIENT_EVIDENCE"]
    assert page["sections"][str(env.sections["list"])]["labels"] == ["CIC_ID_MISMATCH"]

    run.termination_reason = TerminationReason.EXTERNAL_SOURCE_ERROR
    await session.commit()
    page = await _get_page(client, env, headers, page_id)
    assert page["sections"][str(env.sections["period"])]["labels"] == ["EXTERNAL_UNAVAILABLE"]
