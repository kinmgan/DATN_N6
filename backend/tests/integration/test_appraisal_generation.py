"""Sinh section trang thẩm định qua đúng đường sản phẩm: `ConversationService.stream_turn` -> agent
-> parser -> lưu evidence -> callback ghi `appraisal_field_values`. LLM và tool tìm kiếm là giả.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select

from app.core.enums import (
    AssignmentStatus,
    DocumentProcessingStatus,
    TurnStatus,
    UserRole,
    WorkspaceStatus,
)
from app.core.security import hash_password
from app.modules.appraisal.models.records import (
    AppraisalBlockEvent,
    AppraisalFieldValue,
    AppraisalGeneration,
    AppraisalPageVersion,
)
from app.modules.appraisal.models.template import (
    AppraisalField,
    AppraisalPage,
    AppraisalSection,
    AppraisalTemplate,
)
from app.modules.appraisal.services import page_bootstrap
from app.modules.appraisal.services.generation_service import generate_section
from app.modules.conversation.models import InteractionTurn
from app.modules.conversation.repositories.conversation_repository import (
    ConversationThreadRepository,
    InteractionTurnRepository,
)
from app.modules.conversation.services.conversation_service import ConversationService
from app.modules.credit.models import Company, CreditApplication
from app.modules.external_query.dtos.external_query import (
    DirectCicQueryOut,
    WorkspaceLatestExternalQueriesOut,
)
from app.modules.external_query.services.external_query_service import ExternalQueryService
from app.modules.identity.models import User
from app.modules.investigation.models import Evidence
from app.modules.investigation.services import investigation_service
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.knowledge.models import DocumentChunk, DocumentContent
from app.modules.workspace.models import SourceDocument, Workspace, WorkspaceAssignment
from tests.fakes.llm import FakeLLMGateway

pytestmark = pytest.mark.integration

QUOTE = "Doanh thu thuần 2025: 16.288.678.181 đồng; mục đích vay: bổ sung vốn lưu động."


class _SearchStub(BaseTool):
    name = "search_documents"
    description = "stub"
    parameters = {"type": "object", "properties": {"query": {"type": "string"}}}

    def __init__(self, hit: dict[str, Any]):
        self.hit = hit

    async def run(self, **kwargs: Any) -> ToolResult:
        return ToolResult(content={"results": [self.hit]}, sources=[self.hit])


class Env:
    ws_id: uuid.UUID
    analyst_id: uuid.UUID
    chunk_id: uuid.UUID
    sections: dict[str, uuid.UUID]
    fields: dict[str, uuid.UUID]


def _field(section_id, code, source_type, data_type, position, **extra) -> AppraisalField:
    return AppraisalField(
        section_id=section_id,
        code=code,
        name=code.replace("_", " "),
        source_type=source_type,
        data_type=data_type,
        position=position,
        **extra,
    )


async def _seed(session, monkeypatch) -> Env:
    env = Env()
    env.sections, env.fields = {}, {}
    tag = uuid.uuid4().hex[:6]
    users = [
        User(
            username=f"{role.value[:2]}{tag}",
            email=f"{role.value[:2]}{tag}@b.vn",
            password_hash=hash_password("Passw0rd123"),
            role=role,
            is_active=True,
        )
        for role in (UserRole.ADMIN, UserRole.ANALYST)
    ]
    company = Company(company_name="C", tax_code=uuid.uuid4().hex[:10])
    session.add_all([*users, company])
    await session.flush()
    app = CreditApplication(
        company_id=company.company_id,
        requested_amount=Decimal("1000000000.00"),
        loan_term_months=12,
        facility_type="Hạn mức",
        has_collateral=False,
    )
    session.add(app)
    await session.flush()
    ws = Workspace(credit_application_id=app.application_id, title="w", status=WorkspaceStatus.READY)
    content = DocumentContent(
        content_hash=uuid.uuid4().hex + uuid.uuid4().hex,
        mime_type="application/pdf",
        raw_storage_uri="s3://x",
        file_size_bytes=1,
        status=DocumentProcessingStatus.INDEXED,
    )
    session.add_all([ws, content])
    await session.flush()
    chunk = DocumentChunk(content_id=content.content_id, chunk_text=QUOTE, page_number=1, paragraph_index=0)
    session.add_all(
        [
            chunk,
            SourceDocument(
                application_id=app.application_id,
                workspace_id=ws.workspace_id,
                content_id=content.content_id,
                doc_title="BCTC",
                source_url="dms://bctc",
            ),
            WorkspaceAssignment(
                workspace_id=ws.workspace_id,
                admin_id=users[0].user_id,
                analyst_id=users[1].user_id,
                status=AssignmentStatus.ASSIGNED,
            ),
        ]
    )

    template = AppraisalTemplate(name=f"T{tag}", is_active=True)
    session.add(template)
    await session.flush()
    page = AppraisalPage(template_id=template.template_id, title="Tài chính", position=0)
    collateral = AppraisalPage(
        template_id=template.template_id, title="TSBĐ", position=1, show_condition="HAS_COLLATERAL"
    )
    session.add_all([page, collateral])
    await session.flush()
    specs = {
        "period": ("PERIOD", "Phân tích kết quả kinh doanh.", page),
        "list": ("LIST", None, page),
        "system": ("SINGLE", None, page),
        "hidden": ("SINGLE", None, collateral),
    }
    for position, (key, (layout, instruction, owner)) in enumerate(specs.items()):
        section = AppraisalSection(
            page_id=owner.page_id, title=key, layout=layout, instruction=instruction, position=position
        )
        session.add(section)
        await session.flush()
        env.sections[key] = section.section_id

    fields = [
        _field(env.sections["period"], "doanh_thu_thuan", "EXTRACT", "MONEY", 0),
        _field(env.sections["period"], "ros", "FORMULA", "PERCENT", 1, formula_key="ros"),
        _field(env.sections["period"], "nhan_xet", "COMMENTARY", "TEXT", 2),
        _field(env.sections["list"], "to_chuc", "SYSTEM", "TEXT", 0, source_key="cic.debts.lender"),
        _field(env.sections["list"], "du_no", "SYSTEM", "MONEY", 1, source_key="cic.debts.balance"),
        _field(env.sections["list"], "muc_dich", "EXTRACT", "TEXT", 2),
        _field(env.sections["system"], "so_tien", "SYSTEM", "MONEY", 0, source_key="los.requested_amount"),
        _field(env.sections["system"], "co_tsbd", "SYSTEM", "BOOLEAN", 1, source_key="los.has_collateral"),
    ]
    session.add_all(fields)
    await session.flush()
    env.fields = {f.code: f.field_id for f in fields}
    env.ws_id, env.analyst_id, env.chunk_id = ws.workspace_id, users[1].user_id, chunk.chunk_id
    await session.commit()

    hit = {
        "chunk_id": str(chunk.chunk_id),
        "content_id": str(content.content_id),
        "doc_id": str(uuid.uuid4()),
        "doc_title": "BCTC",
        "document_type": "BCTC",
        "source_scope": "workspace",
        "page_number": 1,
        "quote": QUOTE,
    }
    monkeypatch.setattr(investigation_service, "_init_default_tools", lambda *a, **k: [_SearchStub(hit)])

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
                report={
                    "debts": [
                        {"lender": "BIDV", "balance": "140000000000.00"},
                        {"lender": "VCB", "balance": "5.00"},
                    ]
                },
            ),
        )

    monkeypatch.setattr(ExternalQueryService, "get_latest_workspace_snapshots", _snapshots)
    return env


def _cite(env: Env, snippet: str) -> list[dict[str, str]]:
    return [{"chunk_id": str(env.chunk_id), "quote_snippet": snippet}]


def _script(env: Env, fields: list[dict] | None, *, repeat_answer: bool = False) -> FakeLLMGateway:
    body: dict[str, Any] = {
        "final_answer": "Doanh thu ổn định [1].",
        "insufficient_evidence": False,
        "evidences": [{"extracted_content": "Doanh thu 2025", "citations": _cite(env, "16.288.678.181")}],
    }
    if fields is not None:
        body["fields"] = fields
    answer = FakeLLMGateway.answer(json.dumps(body, ensure_ascii=False))
    script = [FakeLLMGateway.tool_call("search_documents", query="doanh thu"), answer]
    if repeat_answer:
        script.append(answer)
    return FakeLLMGateway(script)


async def _generate(env: Env, key: str, llm: FakeLLMGateway, **kwargs) -> str:
    return await generate_section(
        env.ws_id,
        env.sections[key],
        user_id=env.analyst_id,
        conversation_service=ConversationService(llm=llm),
        **kwargs,
    )


async def _generations(session, env: Env, key: str) -> list[AppraisalGeneration]:
    await session.commit()
    stmt = (
        select(AppraisalGeneration)
        .where(AppraisalGeneration.section_id == env.sections[key])
        .order_by(AppraisalGeneration.created_at)
    )
    return list((await session.scalars(stmt)).all())


async def _values(session, generation_id) -> list[AppraisalFieldValue]:
    stmt = select(AppraisalFieldValue).where(AppraisalFieldValue.generation_id == generation_id)
    return list((await session.scalars(stmt)).all())


async def _events(session, generation_id) -> list[AppraisalBlockEvent]:
    stmt = select(AppraisalBlockEvent).where(AppraisalBlockEvent.generation_id == generation_id)
    return list((await session.scalars(stmt)).all())


async def test_period_section_writes_values_evidence_and_flags(session, monkeypatch):
    env = await _seed(session, monkeypatch)
    llm = _script(
        env,
        [
            {"code": "doanh_thu_thuan", "period": "2025", "value": 16288678181,
             "citations": _cite(env, "16.288.678.181")},
            {"code": "doanh_thu_thuan", "period": "2024", "value": 999, "citations": _cite(env, "16.288.678.181")},
            {"code": "doanh_thu_thuan", "period": "2023", "value": "16 tỷ", "citations": _cite(env, "16 tỷ")},
            {"code": "doanh_thu_thuan", "period": "2022", "value": 5,
             "citations": [{"chunk_id": str(uuid.uuid4()), "quote_snippet": "5"}]},
        ],
    )

    assert await _generate(env, "period", llm) == "done"

    [generation] = await _generations(session, env, "period")
    turn = await session.get(InteractionTurn, generation.turn_id)
    assert turn.status == TurnStatus.COMPLETED
    assert generation.requested_by is None and generation.source_fingerprint
    assert {f["code"] for f in generation.fields_used} == {"doanh_thu_thuan", "ros", "nhan_xet"}

    values = {v.period: v for v in await _values(session, generation.generation_id)}
    assert values["2025"].value_number == Decimal("16288678181") and values["2025"].flags == []
    assert values["2024"].flags == ["SOURCE_MISMATCH"]
    assert values["2023"].value_number is None and values["2023"].flags == ["FORMAT_ERROR"]
    assert values["2022"].evidence_id is None and values["2022"].flags == ["CITATION_DROPPED"]

    evidences = (await session.scalars(select(Evidence).where(Evidence.run_id == turn.investigation_run_id))).all()
    cell_ids = {v.evidence_id for v in values.values() if v.evidence_id}
    assert len(evidences) == 4 and len(cell_ids) == 3  # 1 nhận xét + 3 ô có trích dẫn hợp lệ

    [event] = await _events(session, generation.generation_id)
    assert (event.action, event.actor_type) == ("GENERATE", "AI")

    # Ngân sách riêng và chỉ dẫn field đi tới LLM
    assert llm.calls[0]["params"]["max_tokens"] == 8192
    assert any("code=`doanh_thu_thuan`" in str(m.get("content")) for m in llm.calls[0]["messages"])

    # Thread sinh nền bị ẩn khỏi chat và không cho chạy tiếp
    assert await ConversationThreadRepository(session).list_by_workspace(env.ws_id) == []
    assert await InteractionTurnRepository(session).is_appraisal_thread(turn.thread_id) is True


async def test_regenerate_keeps_hint_and_reuses_thread(session, monkeypatch):
    env = await _seed(session, monkeypatch)
    await _generate(env, "period", _script(env, []))
    await _generate(env, "period", _script(env, []), hint="dùng BCTC kiểm toán", requested_by=env.analyst_id)
    await _generate(env, "period", _script(env, []))  # hint=None giữ chỉ dẫn cũ

    first, second, third = await _generations(session, env, "period")
    assert [first.hint, second.hint, third.hint] == [None, "dùng BCTC kiểm toán", "dùng BCTC kiểm toán"]
    turns = [await session.get(InteractionTurn, g.turn_id) for g in (first, second, third)]
    assert len({t.thread_id for t in turns}) == 1
    assert "dùng BCTC kiểm toán" in turns[2].user_query
    [event] = await _events(session, second.generation_id)
    assert (event.action, event.actor_type, event.user_id) == ("REGENERATE", "USER", env.analyst_id)


async def test_list_section_merges_system_rows_with_extracted_cells(session, monkeypatch):
    env = await _seed(session, monkeypatch)
    # LIST không có instruction nhưng có field EXTRACT nên vẫn chạy lượt điều tra
    llm = _script(
        env,
        [{"code": "muc_dich", "row": 1, "value": "bổ sung vốn lưu động",
          "citations": _cite(env, "bổ sung vốn lưu động")}],
    )

    assert await _generate(env, "list", llm) == "done"

    [generation] = await _generations(session, env, "list")
    cells = {(v.field_id, v.row_index): v for v in await _values(session, generation.generation_id)}
    assert cells[(env.fields["to_chuc"], 0)].value_text == "BIDV"
    assert cells[(env.fields["du_no"], 0)].value_number == Decimal("140000000000")
    assert cells[(env.fields["du_no"], 1)].value_number == Decimal("5")
    assert cells[(env.fields["muc_dich"], 1)].evidence_id is not None
    assert cells[(env.fields["du_no"], 0)].evidence_id is None
    assert "row 0:" in (await session.get(InteractionTurn, generation.turn_id)).user_query


async def test_system_only_section_has_no_turn_and_calls_no_llm(session, monkeypatch):
    env = await _seed(session, monkeypatch)
    llm = FakeLLMGateway([])

    assert await _generate(env, "system", llm) == "done"

    assert llm.calls == []
    [generation] = await _generations(session, env, "system")
    assert generation.turn_id is None
    values = {v.field_id: v for v in await _values(session, generation.generation_id)}
    assert values[env.fields["so_tien"]].value_number == Decimal("1000000000")
    assert values[env.fields["co_tsbd"]].value_text == "false"


async def test_invalid_fields_after_repair_records_generation_failed(session, monkeypatch):
    env = await _seed(session, monkeypatch)

    assert await _generate(env, "period", _script(env, None, repeat_answer=True)) == "failed"

    [generation] = await _generations(session, env, "period")
    assert await _values(session, generation.generation_id) == []
    actions = {e.action for e in await _events(session, generation.generation_id)}
    assert actions == {"GENERATE", "GENERATION_FAILED"}


async def test_hidden_page_section_and_unknown_section_are_skipped(session, monkeypatch):
    env = await _seed(session, monkeypatch)
    assert await _generate(env, "hidden", FakeLLMGateway([])) == "skipped"
    assert (
        await generate_section(env.ws_id, uuid.uuid4(), user_id=env.analyst_id) == "skipped"
    )


async def test_on_ready_creates_pages_and_enqueues_one_job_per_section(session, monkeypatch):
    env = await _seed(session, monkeypatch)
    enqueue = AsyncMock()
    monkeypatch.setattr(page_bootstrap, "enqueue_job_payload", enqueue)

    assert await page_bootstrap.enqueue_appraisal_on_ready(env.ws_id) is True

    payloads = [call.args[0] for call in enqueue.await_args_list]
    assert [p.section_id for p in payloads] == [env.sections[k] for k in ("period", "list", "system")]
    assert len({p.build_job_id() for p in payloads}) == 3
    await session.commit()
    versions = (
        await session.scalars(select(AppraisalPageVersion).where(AppraisalPageVersion.workspace_id == env.ws_id))
    ).all()
    assert [v.version_no for v in versions] == [1]  # trang TSBĐ bị ẩn vì hồ sơ không có tài sản bảo đảm
    assert [n["attrs"]["sectionId"] for n in versions[0].doc["content"]] == [str(p.section_id) for p in payloads]

    # Gọi lại khi đã sinh: không xếp hàng nữa, không tạo thêm phiên bản
    await _generate(env, "system", FakeLLMGateway([]))
    enqueue.reset_mock()
    assert await page_bootstrap.enqueue_appraisal_on_ready(env.ws_id) is False
    enqueue.assert_not_awaited()
