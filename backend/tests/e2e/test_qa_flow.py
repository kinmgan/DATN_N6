"""Backend API E2E tests trên PostgreSQL + pgvector thật cho toàn bộ luồng Hỏi đáp AI ReAct.

Không cần vLLM thật: dùng `FakeLLMGateway` + `FakeEmbedder` + `EXTERNAL_MODE=mock` (dữ liệu `seed/`).
Bao phủ:
1. Kịch bản E2E 1: ReAct đa bước qua SSE `/turns/stream` phủ đủ 5 Core Tools Tuần 8
   (`list_documents`, `search_documents`, `query_cic`, `query_t24`, `calculate`),
   kiểm chứng bơm LOS Workspace Context Header, Guardrail lọc UUID bịa đặt,
   lưu `Evidence -> Citation -> CitationReference` đa hình XOR xuống PostgreSQL thật,
   và khép kín UC-07 (xem nguồn chunk & bản ghi CIC), UC-08 (Bookmark), UC-09 (Feedback + Langfuse Score).
2. Kịch bản E2E 2: Chạm trần `agent_max_steps` -> `Force Final Synthesis` trên DB thật
   (`RunStatus.COMPLETED`, `TerminationReason.MAX_STEPS_EXCEEDED`).
3. Kịch bản E2E 3: Đóng Workspace (`WorkspaceStatus.CLOSED`) -> thu hồi quyền truy cập tức thì (`403`)
   trên toàn bộ API của chuyên viên.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import (
    AssignmentStatus,
    DocumentProcessingStatus,
    RunStatus,
    SourceSystemStatus,
    TerminationReason,
    TurnStatus,
    UserRole,
    WorkspaceStatus,
)
from app.core.security import hash_password
from app.modules.credit.models import Company, CreditApplication
from app.modules.external_query.models import ExternalQueryRecord, ExternalSourceSystem
from app.modules.identity.models import User
from app.modules.investigation.models import (
    Citation,
    CitationReference,
    Evidence,
    InvestigationRun,
)
from app.modules.knowledge.models import (
    DocumentChunk,
    DocumentContent,
    KnowledgeCategory,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
)
from app.modules.workspace.models import SourceDocument, Workspace, WorkspaceAssignment
from tests.fakes import FakeEmbedder, FakeLLMGateway

pytestmark = pytest.mark.e2e


@dataclass(slots=True)
class _SeededE2EEnv:
    admin_id: uuid.UUID
    a1_id: uuid.UUID
    a1_username: str
    ws_id: uuid.UUID
    ws_content_id: uuid.UUID
    ws_chunk_id: uuid.UUID
    ws_bbox: list[dict[str, Any]]
    kb_content_id: uuid.UUID
    kb_chunk_id: uuid.UUID


class _DummySpan:
    def __init__(self) -> None:
        self.id = str(uuid.uuid4())

    def end(self, **_: Any) -> None:
        return None


class _DummyTrace:
    def __init__(self, trace_id: str | None = None) -> None:
        self.id = trace_id or str(uuid.uuid4())

    def span(self, **_: Any) -> _DummySpan:
        return _DummySpan()

    def update(self, **_: Any) -> None:
        return None


class _SpyTelemetry:
    """Telemetry giả dùng để bắt lệnh ghi điểm Langfuse `score(...)` trong E2E test."""

    enabled = False

    def __init__(self) -> None:
        self.scores: list[dict[str, Any]] = []

    def trace(self, *args: Any, **kwargs: Any) -> _DummyTrace:
        return _DummyTrace(trace_id=kwargs.get("id"))

    def score(
        self,
        *,
        trace_id: str,
        name: str,
        value: float,
        comment: str | None = None,
    ) -> None:
        self.scores.append(
            {
                "trace_id": trace_id,
                "name": name,
                "value": value,
                "comment": comment,
            }
        )


@pytest.fixture
async def client(session: AsyncSession):
    from app.run_api import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        yield c


async def _login(client: httpx.AsyncClient, username: str, password: str = "pw") -> dict[str, str]:
    r = await client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _parse_sse_events(raw_text: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for block in raw_text.strip().split("\n\n"):
        for line in block.splitlines():
            if line.startswith("data:"):
                events.append(json.loads(line[5:].strip()))
    return events


async def _seed_full_workspace(session: AsyncSession, embedder: FakeEmbedder) -> _SeededE2EEnv:
    admin = User(
        username="adm_e2e",
        email="adm_e2e@bank.vn",
        password_hash=hash_password("pw"),
        role=UserRole.ADMIN,
    )
    a1 = User(
        username="a1_e2e",
        email="a1_e2e@bank.vn",
        password_hash=hash_password("pw"),
        role=UserRole.ANALYST,
    )
    company = Company(
        company_name="Công ty Cổ phần Thép Hoà Bình",
        company_type="CP",
        tax_code="0101234567",
        cif_code="CIF000001",
        charter_capital=Decimal("350000000000"),
        legal_representative="Nguyễn Văn An",
        industry="Sản xuất kim loại",
    )
    cic_sys = ExternalSourceSystem(
        system_name="Trung tâm Thông tin Tín dụng Quốc gia (CIC)",
        system_code="CIC",
        status=SourceSystemStatus.HEALTHY,
    )
    t24_sys = ExternalSourceSystem(
        system_name="Core Banking Temenos T24",
        system_code="T24",
        status=SourceSystemStatus.HEALTHY,
    )
    session.add_all([admin, a1, company, cic_sys, t24_sys])
    await session.flush()

    credit_app = CreditApplication(
        company_id=company.company_id,
        requested_amount=Decimal("80000000000"),
        currency="VND",
        loan_term_months=36,
        facility_type="Hạn mức tín dụng ngắn hạn",
        has_collateral=True,
        loan_purpose="Bổ sung vốn lưu động nhập khẩu phôi thép",
    )
    session.add(credit_app)
    await session.flush()

    ws = Workspace(
        credit_application_id=credit_app.application_id,
        title="Hồ sơ thẩm định E2E - Thép Hoà Bình",
        status=WorkspaceStatus.READY,
    )
    session.add(ws)
    await session.flush()

    session.add(
        WorkspaceAssignment(
            workspace_id=ws.workspace_id,
            admin_id=admin.user_id,
            analyst_id=a1.user_id,
            status=AssignmentStatus.ASSIGNED,
        )
    )

    ws_content = DocumentContent(
        content_hash=hashlib.sha256(b"e2e-bctc-2025-thep-hoa-binh").hexdigest(),
        mime_type="application/pdf",
        raw_storage_uri="s3://seed/e2e_bctc_2025.pdf",
        file_size_bytes=256_000,
        page_count=12,
        status=DocumentProcessingStatus.INDEXED,
    )
    kb_content = DocumentContent(
        content_hash=hashlib.sha256(b"e2e-kb-credit-policy-2025").hexdigest(),
        mime_type="application/pdf",
        raw_storage_uri="s3://seed/e2e_kb_policy_2025.pdf",
        file_size_bytes=128_000,
        page_count=8,
        status=DocumentProcessingStatus.INDEXED,
    )
    session.add_all([ws_content, kb_content])
    await session.flush()

    src_doc = SourceDocument(
        application_id=credit_app.application_id,
        workspace_id=ws.workspace_id,
        content_id=ws_content.content_id,
        doc_title="BCTC Kiểm toán 2025 - Thép Hoà Bình.pdf",
        document_type="BCTC",
        source_url="dms://e2e-bctc-2025.pdf",
    )
    kb_cat = KnowledgeCategory(title="Quy định tín dụng nội bộ")
    session.add_all([src_doc, kb_cat])
    await session.flush()

    kb_doc = KnowledgeDocument(knowledge_category_id=kb_cat.knowledge_category_id)
    session.add(kb_doc)
    await session.flush()

    kb_ver = KnowledgeDocumentVersion(
        knowledge_document_id=kb_doc.doc_id,
        content_id=kb_content.content_id,
        version_number=1,
        title="Quy định giới hạn tỷ lệ D/E và LTV KHDN 2025.pdf",
        effective_date=date(2025, 1, 1),
        expiry_date=None,
    )
    session.add(kb_ver)

    ws_chunk_text = (
        "Thuyết minh BCTC 2025: Tổng nợ vay ngân hàng của Thép Hoà Bình là 150 tỷ đồng; "
        "Vốn chủ sở hữu đạt 350 tỷ đồng."
    )
    kb_chunk_text = (
        "Điều 12 Quy định tín dụng nội bộ: Tỷ lệ Nợ vay trên Vốn chủ sở hữu (D/E) "
        "khuyến nghị không vượt quá 1.5 lần đối với doanh nghiệp sản xuất thép."
    )
    vecs = await embedder.embed([ws_chunk_text, kb_chunk_text])

    ws_bbox = [
        {
            "page": 5,
            "x0": 64.0,
            "y0": 180.0,
            "x1": 532.0,
            "y1": 245.0,
            "page_width": 595.28,
            "page_height": 841.89,
        }
    ]
    kb_bbox = [
        {
            "page": 3,
            "x0": 58.0,
            "y0": 110.0,
            "x1": 525.0,
            "y1": 160.0,
            "page_width": 595.28,
            "page_height": 841.89,
        }
    ]

    ws_chunk = DocumentChunk(
        content_id=ws_content.content_id,
        chunk_text=ws_chunk_text,
        page_number=5,
        paragraph_index=2,
        bounding_boxes=ws_bbox,
        embedding=vecs[0],
        embedding_model=embedder.model_name,
        embedding_dim=embedder.dim,
    )
    kb_chunk = DocumentChunk(
        content_id=kb_content.content_id,
        chunk_text=kb_chunk_text,
        page_number=3,
        paragraph_index=1,
        bounding_boxes=kb_bbox,
        embedding=vecs[1],
        embedding_model=embedder.model_name,
        embedding_dim=embedder.dim,
    )
    session.add_all([ws_chunk, kb_chunk])
    await session.flush()

    env = _SeededE2EEnv(
        admin_id=admin.user_id,
        a1_id=a1.user_id,
        a1_username=a1.username,
        ws_id=ws.workspace_id,
        ws_content_id=ws_content.content_id,
        ws_chunk_id=ws_chunk.chunk_id,
        ws_bbox=ws_bbox,
        kb_content_id=kb_content.content_id,
        kb_chunk_id=kb_chunk.chunk_id,
    )
    await session.commit()
    return env


# ============================================================================
# Kịch bản E2E 1 — Full ReAct 5 Core Tools + LOS Header + Guardrail XOR + UC-07/08/09
# ============================================================================


async def test_e2e_react_investigation_with_polymorphic_citations_and_analyst_actions(
    client: httpx.AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    embedder = FakeEmbedder()
    env = await _seed_full_workspace(session, embedder)
    headers = await _login(client, env.a1_username)

    # Bước 1: Tạo Thread mới
    r_thread = await client.post(
        f"/api/v1/workspaces/{env.ws_id}/threads",
        json={"title": "Đối chiếu D/E, CIC và T24 Thép Hoà Bình"},
        headers=headers,
    )
    assert r_thread.status_code == 201, r_thread.text
    thread_id = r_thread.json()["thread_id"]

    # Bước 2: Script 5 lượt gọi FakeLLMGateway phủ đủ 5/5 Core Tools Tuần 8 + 1 UUID ảo giác
    fake_chunk_uuid = "00000000-0000-0000-0000-000000000000"
    final_json_payload = {
        "final_answer": (
            "Theo BCTC 2025, tổng nợ vay ngân hàng của **Công ty Cổ phần Thép Hoà Bình** "
            "là **150 tỷ đồng** trên vốn chủ sở hữu **350 tỷ đồng** (tỷ lệ D/E ≈ **0.43 lần**). "
            "Đối chiếu CIC ghi nhận dư nợ thực tế **210 tỷ đồng** (nhóm 1) và Core Banking T24 "
            "ghi nhận số dư CASA **12,5 tỷ đồng**, doanh số ghi Có 12 tháng **130 tỷ đồng**."
        ),
        "insufficient_evidence": False,
        "evidences": [
            {
                "extracted_content": (
                    "BCTC 2025 ghi nhận nợ vay 150 tỷ / VCSH 350 tỷ (D/E = 0.4286); "
                    "CIC ghi nhận dư nợ 210 tỷ (nhóm 1); T24 ghi nhận số dư CASA 12.5 tỷ."
                ),
                "reasoning_notes": (
                    "Đã kiểm tra danh mục tài liệu, đối chiếu BCTC 2025, truy vấn CIC/T24 "
                    "và tính tỷ lệ D/E qua công cụ calculate."
                ),
                "confidence_score": 0.97,
                "citations": [
                    {
                        "chunk_id": str(env.ws_chunk_id),
                        "quote_snippet": "Tổng nợ vay ngân hàng của Thép Hoà Bình là 150 tỷ đồng; Vốn chủ sở hữu đạt 350 tỷ đồng.",
                    },
                    {
                        "chunk_id": "CIC",
                        "quote_snippet": "Báo cáo CIC (MST 0101234567): Điểm tín dụng 720, Nhóm nợ 1, Tổng dư nợ 210 tỷ VND.",
                    },
                    {
                        "chunk_id": "T24",
                        "quote_snippet": "Core Banking T24 (CIF CIF000001): Số dư CASA 12,5 tỷ VND, Doanh số ghi Có 12T 130 tỷ VND.",
                    },
                    {
                        "chunk_id": fake_chunk_uuid,
                        "quote_snippet": "Trích dẫn ảo giác bắt buộc phải bị Guardrail loại bỏ.",
                    },
                ],
            }
        ],
    }

    fake_llm = FakeLLMGateway(
        [
            # Call 1: IntentGate -> INVESTIGATE
            FakeLLMGateway.intent("INVESTIGATE", logprob=-0.01),
            # Call 2 (Step 0): list_documents
            FakeLLMGateway.tool_call("list_documents", scope="all"),
            # Call 3 (Step 1): gọi song song 3 tools search_documents + query_cic + query_t24
            FakeLLMGateway.tool_calls(
                [
                    ("search_documents", {"query": "tổng nợ vay và vốn chủ sở hữu 2025", "scope": "all"}),
                    ("query_cic", {"tax_code": "0101234567"}),
                    ("query_t24", {"cif_code": "CIF000001"}),
                ]
            ),
            # Call 4 (Step 2): calculate D/E
            FakeLLMGateway.tool_call(
                "calculate",
                formula_name="Tỷ lệ Nợ vay trên Vốn chủ sở hữu (D/E)",
                expression="round(debt / equity, 4)",
                variables={"debt": 150, "equity": 350},
                unit="lần",
            ),
            # Call 5 (Step 3): Synthesis JSON kèm trích dẫn đa hình & 1 UUID bịa đặt
            FakeLLMGateway.answer(json.dumps(final_json_payload, ensure_ascii=False)),
        ]
    )
    spy_telemetry = _SpyTelemetry()

    monkeypatch.setattr(
        "app.modules.conversation.services.conversation_service.get_llm_gateway",
        lambda: fake_llm,
    )
    monkeypatch.setattr(
        "app.modules.investigation.services.investigation_service.get_llm_gateway",
        lambda: fake_llm,
    )
    monkeypatch.setattr(
        "app.modules.knowledge.services.knowledge_service.get_embedder",
        lambda: embedder,
    )
    monkeypatch.setattr(
        "app.modules.conversation.services.conversation_service.get_telemetry",
        lambda: spy_telemetry,
    )

    # Bước 3: Stream SSE & kiểm chứng toàn bộ sự kiện, LOS Header, Guardrail & DB thật
    r_stream = await client.post(
        f"/api/v1/workspaces/{env.ws_id}/threads/{thread_id}/turns/stream",
        json={
            "query": (
                "Phân tích tỷ lệ D/E trên BCTC 2025 và đối chiếu chéo dư nợ CIC, dòng tiền T24 "
                "của Công ty Cổ phần Thép Hoà Bình."
            )
        },
        headers=headers,
    )
    assert r_stream.status_code == 200, r_stream.text
    events = _parse_sse_events(r_stream.text)

    # Kiểm chứng 5 lượt gọi LLM & khối LOS Workspace Context Header ở Call 2 (AgentLoop Step 0)
    assert len(fake_llm.calls) == 5
    agent_system_msg = fake_llm.calls[1]["messages"][0]["content"]
    assert "[THÔNG TIN HỒ SƠ TÍN DỤNG HIỆN TẠI (HỆ THỐNG LOS)]" in agent_system_msg
    assert "Công ty Cổ phần Thép Hoà Bình" in agent_system_msg
    assert "0101234567" in agent_system_msg
    assert "CIF000001" in agent_system_msg

    # Kiểm chứng chuỗi sự kiện SSE có đủ các giai đoạn & đủ 5 Core Tools
    event_types = [e["type"] for e in events]
    assert event_types[0] == "turn_started"
    assert "intent_decided" in event_types
    assert "run_started" in event_types
    assert "token" in event_types
    assert event_types[-1] == "final"

    intent_ev = next(e for e in events if e["type"] == "intent_decided")
    assert intent_ev["intent"] == "INVESTIGATE"

    executed_tools = [
        e["tool"]
        for e in events
        if e["type"] == "step" and e.get("phase") == "tool_execution"
    ]
    assert executed_tools == [
        "list_documents",
        "search_documents",
        "query_cic",
        "query_t24",
        "calculate",
    ]

    final_ev = events[-1]
    final_turn = final_ev["turn"]
    turn_id = final_turn["turn_id"]
    run_id = uuid.UUID(final_turn["investigation_run_id"])

    assert final_turn["status"] == TurnStatus.COMPLETED.value
    assert final_turn["run_status"] == RunStatus.COMPLETED.value
    assert final_turn["termination_reason"] == TerminationReason.GOAL_REACHED.value
    assert final_turn["iteration_steps"] == 4

    # Kiểm chứng GET /threads/{thread_id} trả về payload khớp hoàn toàn với sự kiện SSE final
    r_detail = await client.get(
        f"/api/v1/workspaces/{env.ws_id}/threads/{thread_id}",
        headers=headers,
    )
    assert r_detail.status_code == 200, r_detail.text
    detail_turns = r_detail.json()["turns"]
    assert len(detail_turns) == 1
    persisted_turn = detail_turns[0]
    assert persisted_turn["turn_id"] == turn_id
    assert persisted_turn["status"] == "COMPLETED"
    assert persisted_turn["run_status"] == "COMPLETED"
    assert persisted_turn["termination_reason"] == "GOAL_REACHED"
    assert persisted_turn["iteration_steps"] == 4

    # Kiểm chứng Guardrail 100%: fake_chunk_uuid bị loại bỏ, giữ đúng 3 citations đa hình hợp lệ
    for turn_payload in (final_turn, persisted_turn):
        assert len(turn_payload["evidences"]) == 1
        citations = turn_payload["evidences"][0]["citations"]
        assert len(citations) == 3
        assert all(c.get("chunk_id") != fake_chunk_uuid for c in citations)

    citations = persisted_turn["evidences"][0]["citations"]
    doc_cits = [c for c in citations if c["source_type"] == "DOCUMENT_CHUNK"]
    ext_cits = [c for c in citations if c["source_type"] == "EXTERNAL_RECORD"]
    assert len(doc_cits) == 1
    assert len(ext_cits) == 2

    doc_cit = doc_cits[0]
    assert doc_cit["chunk_id"] == str(env.ws_chunk_id)
    assert doc_cit["content_id"] == str(env.ws_content_id)
    assert doc_cit["doc_title"] == "BCTC Kiểm toán 2025 - Thép Hoà Bình.pdf"
    assert doc_cit["page_number"] == 5
    assert doc_cit["bounding_boxes"] == env.ws_bbox
    assert doc_cit["quote_snippet"]

    ext_by_code = {c["system_code"]: c for c in ext_cits}
    assert set(ext_by_code.keys()) == {"CIC", "T24"}
    assert ext_by_code["CIC"]["lookup_key"] == "0101234567"
    assert ext_by_code["CIC"]["external_query_record_id"]
    assert ext_by_code["T24"]["lookup_key"] == "CIF000001"
    assert ext_by_code["T24"]["external_query_record_id"]

    # Kiểm chứng trực tiếp trong PostgreSQL: external_query_records & citation_references XOR
    session.expire_all()
    eqr_rows = (
        await session.scalars(
            select(ExternalQueryRecord).where(ExternalQueryRecord.run_id == run_id)
        )
    ).all()
    assert len(eqr_rows) == 2
    assert all(r.user_id is None and r.run_id == run_id for r in eqr_rows)
    assert {r.lookup_key for r in eqr_rows} == {"0101234567", "CIF000001"}

    ev_rows = (
        await session.scalars(select(Evidence).where(Evidence.run_id == run_id))
    ).all()
    assert len(ev_rows) == 1
    cit_rows = (
        await session.scalars(select(Citation).where(Citation.evidence_id == ev_rows[0].evidence_id))
    ).all()
    assert len(cit_rows) == 3
    ref_rows = (
        await session.scalars(
            select(CitationReference).where(
                CitationReference.citation_id.in_([c.citation_id for c in cit_rows])
            )
        )
    ).all()
    assert len(ref_rows) == 3
    for ref in ref_rows:
        # Ràng buộc đa hình XOR: đúng 1 trong 2 cột khác None
        assert (ref.document_chunk_id is not None) != (ref.external_query_record_id is not None)

    # Bước 4: Khép kín UC-07 (xem nguồn chunk & bản ghi CIC), UC-08 (Bookmark), UC-09 (Feedback)
    r_chunks = await client.get(
        f"/api/v1/workspaces/{env.ws_id}/documents/{doc_cit['content_id']}/chunks",
        headers=headers,
    )
    assert r_chunks.status_code == 200, r_chunks.text
    chunks_payload = r_chunks.json()["chunks"]
    assert any(
        c["chunk_id"] == str(env.ws_chunk_id) and c["bounding_boxes"] == env.ws_bbox
        for c in chunks_payload
    )

    cic_record_id = ext_by_code["CIC"]["external_query_record_id"]
    r_cic_rec = await client.get(
        f"/api/v1/workspaces/{env.ws_id}/external-queries/{cic_record_id}",
        headers=headers,
    )
    assert r_cic_rec.status_code == 200, r_cic_rec.text
    cic_rec_data = r_cic_rec.json()
    assert cic_rec_data["system_code"] == "CIC"
    assert cic_rec_data["lookup_key"] == "0101234567"
    assert cic_rec_data["initiated_by"] == "AI_AGENT"

    # UC-08: Lưu Bookmark
    r_bm = await client.put(
        f"/api/v1/workspaces/{env.ws_id}/threads/{thread_id}/turns/{turn_id}/bookmark",
        json={"note": "Đã đối chiếu D/E và CIC"},
        headers=headers,
    )
    assert r_bm.status_code == 200, r_bm.text

    # UC-09: Gửi Feedback GOOD & kiểm chứng Langfuse Telemetry Score
    r_fb = await client.put(
        f"/api/v1/workspaces/{env.ws_id}/threads/{thread_id}/turns/{turn_id}/feedback",
        json={"rating": "GOOD", "reasons": []},
        headers=headers,
    )
    assert r_fb.status_code == 200, r_fb.text
    assert spy_telemetry.scores == [
        {
            "trace_id": turn_id,
            "name": "analyst_feedback",
            "value": 1.0,
            "comment": None,
        }
    ]

    # Xác nhận Bookmark xuất hiện ở GET /workspaces/{ws_id}/bookmarks & Feedback ở GET /threads/{thread_id}
    r_bms = await client.get(f"/api/v1/workspaces/{env.ws_id}/bookmarks", headers=headers)
    assert r_bms.status_code == 200, r_bms.text
    bms = r_bms.json()
    assert len(bms) == 1
    assert bms[0]["turn_id"] == turn_id
    assert bms[0]["note"] == "Đã đối chiếu D/E và CIC"

    r_thread_after = await client.get(
        f"/api/v1/workspaces/{env.ws_id}/threads/{thread_id}",
        headers=headers,
    )
    assert r_thread_after.status_code == 200
    turn_after = r_thread_after.json()["turns"][0]
    assert turn_after["bookmark"]["note"] == "Đã đối chiếu D/E và CIC"
    assert turn_after["feedback"]["rating"] == "GOOD"


# ============================================================================
# Kịch bản E2E 2 — Force Final Synthesis khi chạm trần agent_max_steps trên DB thật
# ============================================================================


async def test_e2e_force_final_synthesis_on_max_steps_exceeded(
    client: httpx.AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    embedder = FakeEmbedder()
    env = await _seed_full_workspace(session, embedder)
    headers = await _login(client, env.a1_username)

    r_thread = await client.post(
        f"/api/v1/workspaces/{env.ws_id}/threads",
        json={"title": "Kiểm tra Force Final Synthesis"},
        headers=headers,
    )
    assert r_thread.status_code == 201
    thread_id = r_thread.json()["thread_id"]

    # Cấu hình ngân sách nhỏ: agent_max_steps = 2
    real_settings = get_settings()
    limited_settings = SimpleNamespace(
        llm_model=real_settings.llm_model,
        llm_temperature=real_settings.llm_temperature,
        llm_top_p=real_settings.llm_top_p,
        agent_max_steps=2,
        agent_max_tool_calls=real_settings.agent_max_tool_calls,
        agent_timeout_seconds=real_settings.agent_timeout_seconds,
    )
    monkeypatch.setattr(
        "app.modules.investigation.services.investigation_service.get_settings",
        lambda: limited_settings,
    )

    synth_payload = {
        "final_answer": (
            "Tổng hợp nhanh do chạm trần số bước: Nợ vay ngân hàng trên BCTC 2025 là **150 tỷ đồng**, "
            "vốn chủ sở hữu đạt **350 tỷ đồng**."
        ),
        "insufficient_evidence": False,
        "evidences": [
            {
                "extracted_content": "Nợ vay ngân hàng 150 tỷ đồng; Vốn chủ sở hữu 350 tỷ đồng.",
                "reasoning_notes": "Tổng hợp bắt buộc từ working_memory khi chạm trần max_steps=2.",
                "confidence_score": 0.9,
                "citations": [
                    {
                        "chunk_id": str(env.ws_chunk_id),
                        "quote_snippet": "Tổng nợ vay ngân hàng của Thép Hoà Bình là 150 tỷ đồng; Vốn chủ sở hữu đạt 350 tỷ đồng.",
                    }
                ],
            }
        ],
    }

    fake_llm = FakeLLMGateway(
        [
            # Call 1: IntentGate -> INVESTIGATE
            FakeLLMGateway.intent("INVESTIGATE", logprob=-0.01),
            # Call 2 (Step 0): list_documents -> state.step = 1
            FakeLLMGateway.tool_call("list_documents", scope="all"),
            # Call 3 (Step 1): search_documents -> state.step = 2 (chạm trần max_steps=2!)
            FakeLLMGateway.tool_call("search_documents", query="tổng nợ vay vốn chủ sở hữu 2025", scope="all"),
            # Call 4 (Force Final Synthesis, tools=None): tổng hợp từ working_memory -> state.step = 3
            FakeLLMGateway.answer(json.dumps(synth_payload, ensure_ascii=False)),
        ]
    )

    monkeypatch.setattr(
        "app.modules.conversation.services.conversation_service.get_llm_gateway",
        lambda: fake_llm,
    )
    monkeypatch.setattr(
        "app.modules.investigation.services.investigation_service.get_llm_gateway",
        lambda: fake_llm,
    )
    monkeypatch.setattr(
        "app.modules.knowledge.services.knowledge_service.get_embedder",
        lambda: embedder,
    )

    r_stream = await client.post(
        f"/api/v1/workspaces/{env.ws_id}/threads/{thread_id}/turns/stream",
        json={"query": "Kiểm tra tổng nợ vay và vốn chủ sở hữu năm 2025?"},
        headers=headers,
    )
    assert r_stream.status_code == 200, r_stream.text
    events = _parse_sse_events(r_stream.text)

    # Xác nhận sự kiện SSE force_final_synthesis đã được phát
    assert any(
        e["type"] == "step" and e.get("phase") == "force_final_synthesis"
        for e in events
    )
    # Call 4 (Force Final Synthesis) phải gọi LLM với tools=None
    assert len(fake_llm.calls) == 4
    assert fake_llm.calls[3]["tools"] is None

    final_ev = events[-1]
    assert final_ev["type"] == "final"
    assert final_ev["termination"] == TerminationReason.MAX_STEPS_EXCEEDED.value
    final_turn = final_ev["turn"]
    assert final_turn["status"] == TurnStatus.COMPLETED.value
    assert final_turn["run_status"] == RunStatus.COMPLETED.value
    assert final_turn["termination_reason"] == TerminationReason.MAX_STEPS_EXCEEDED.value
    assert len(final_turn["evidences"]) == 1
    assert final_turn["evidences"][0]["citations"][0]["chunk_id"] == str(env.ws_chunk_id)

    # Kiểm chứng trực tiếp trong PostgreSQL
    run_id = uuid.UUID(final_turn["investigation_run_id"])
    session.expire_all()
    db_run = await session.get(InvestigationRun, run_id)
    assert db_run is not None
    assert db_run.status == RunStatus.COMPLETED
    assert db_run.termination_reason == TerminationReason.MAX_STEPS_EXCEEDED
    assert db_run.completed_at is not None


# ============================================================================
# Kịch bản E2E 3 — Đóng Workspace (CLOSED) thu hồi quyền truy cập tức thì (403)
# ============================================================================


async def test_e2e_closed_workspace_immediately_revokes_analyst_access(
    client: httpx.AsyncClient,
    session: AsyncSession,
):
    embedder = FakeEmbedder()
    env = await _seed_full_workspace(session, embedder)
    headers = await _login(client, env.a1_username)

    # 1. Khi Workspace đang READY -> chuyên viên a1 thao tác bình thường
    assert (await client.get(f"/api/v1/workspaces/{env.ws_id}", headers=headers)).status_code == 200
    assert (await client.get(f"/api/v1/workspaces/{env.ws_id}/documents", headers=headers)).status_code == 200
    r_thread = await client.post(
        f"/api/v1/workspaces/{env.ws_id}/threads",
        json={"title": "Luồng trước khi đóng hồ sơ"},
        headers=headers,
    )
    assert r_thread.status_code == 201
    thread_id = r_thread.json()["thread_id"]

    # 2. Mô phỏng sự kiện Admin đóng hồ sơ vay -> Workspace chuyển sang CLOSED
    ws_row = await session.get(Workspace, env.ws_id)
    assert ws_row is not None
    ws_row.status = WorkspaceStatus.CLOSED
    await session.commit()

    # 3. Chuyên viên a1 lập tức nhận 403 Forbidden trên toàn bộ API của Workspace
    assert (await client.get(f"/api/v1/workspaces/{env.ws_id}", headers=headers)).status_code == 403
    assert (
        await client.get(f"/api/v1/workspaces/{env.ws_id}/documents", headers=headers)
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/workspaces/{env.ws_id}/external-queries/cic",
            json={"tax_code": None},
            headers=headers,
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/workspaces/{env.ws_id}/threads/{thread_id}/turns/stream",
            json={"query": "Thử hỏi sau khi đóng hồ sơ"},
            headers=headers,
        )
    ).status_code == 403
