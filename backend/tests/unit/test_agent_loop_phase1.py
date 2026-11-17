"""Unit tests cho Phase 1 — Agent Harness MVP (ReAct Loop, 3 Core Tools, Parser & Guardrail, DB Persistence)."""

from __future__ import annotations

import json
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest

from app.core.enums import RunStatus, TerminationReason, TurnStatus
from app.infrastructure.llm_gateway.types import ChatResult, ToolCall
from app.modules.conversation.models import InteractionTurn
from app.modules.conversation.repositories.conversation_repository import (
    InteractionTurnRepository,
)
from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.parser import (
    extract_json_object,
    parse_agent_final_output,
    strip_thinking_tags,
)
from app.modules.investigation.agent.prompts import (
    FORCE_FINAL_SYNTHESIS_PROMPT,
    SYSTEM_PROMPT,
    build_shared_prefix_messages,
)
from app.modules.investigation.agent.state import (
    AgentState,
    ChunkMemoryItem,
)
from app.modules.investigation.models import (
    Citation,
    CitationReference,
    Evidence,
    InvestigationRun,
)
from app.modules.investigation.repositories.investigation_repository import (
    CitationReferenceRepository,
    CitationRepository,
    EvidenceRepository,
    InvestigationRunRepository,
)
from app.modules.investigation.services.investigation_service import (
    InvestigationService,
)
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.investigation.tools.calculate import CalculateTool
from app.modules.investigation.tools.search_documents import SearchDocumentsTool
from tests.fakes.llm import FakeLLMGateway

# ============================================================================
# 1. Test CalculateTool (Safe AST Evaluation & Financial Formulas)
# ============================================================================


@pytest.mark.asyncio
async def test_calculate_tool_expressions_and_multi_variable_formulas():
    """Kiểm thử CalculateTool với biểu thức cơ bản, công thức nhiều biến và hàm toán học an toàn."""
    tool = CalculateTool()

    # 1. Biểu thức số học trực tiếp (Chênh lệch vốn điều lệ)
    res_basic = await tool.run(
        formula_name="Chênh lệch vốn điều lệ",
        expression="50000000000 - 35000000000",
        unit="đồng",
    )
    assert res_basic.is_error is False
    assert res_basic.content["result"] == 15_000_000_000.0
    assert res_basic.content["unit"] == "đồng"
    assert len(res_basic.sources) == 1
    assert res_basic.sources[0]["calculation"]["formula_name"] == "Chênh lệch vốn điều lệ"

    # 2. Công thức nhiều biến: Tăng trưởng doanh thu thuần (%)
    res_growth = await tool.run(
        formula_name="Tăng trưởng doanh thu thuần 2024",
        expression="round((doanh_thu_2024 - doanh_thu_2023) / doanh_thu_2023 * 100, 2)",
        variables={"doanh_thu_2024": 150_000_000_000, "doanh_thu_2023": 120_000_000_000},
        unit="%",
        period="FY2024",
    )
    assert res_growth.is_error is False
    assert res_growth.content["result"] == 25.0
    assert res_growth.content["unit"] == "%"
    assert res_growth.content["period"] == "FY2024"

    # 3. Công thức vòng quay vốn lưu động & hàm min/max/abs/sum
    res_turnover = await tool.run(
        formula_name="Vòng quay vốn lưu động 2024",
        expression="doanh_thu_thuan / ((ts_ngan_han_dau_ky + ts_ngan_han_cuoi_ky) / 2)",
        variables={
            "doanh_thu_thuan": 180_000,
            "ts_ngan_han_dau_ky": 55_000,
            "ts_ngan_han_cuoi_ky": 65_000,
        },
        unit="vòng/năm",
    )
    assert res_turnover.is_error is False
    assert res_turnover.content["result"] == 3.0

    res_funcs = await tool.run(
        formula_name="Kiểm tra hàm tổng hợp",
        expression="sum([abs(-10), min(20, 30), max(5, 15)])",
    )
    assert res_funcs.is_error is False
    assert res_funcs.content["result"] == 45.0


@pytest.mark.asyncio
async def test_calculate_tool_error_handling_and_ast_security():
    """Kiểm thử CalculateTool bắt lỗi chia cho 0, thiếu biến và chặn biểu thức không an toàn."""
    tool = CalculateTool()

    # 1. Chia cho 0 -> trả về is_error=True, không làm crash
    res_div_zero = await tool.run(
        formula_name="Hệ số thanh toán tức thời",
        expression="tien_mat / no_ngan_han",
        variables={"tien_mat": 5000, "no_ngan_han": 0},
    )
    assert res_div_zero.is_error is True
    assert "chia cho 0" in res_div_zero.content["error"].lower()

    # 2. Biến chưa khai báo trong variables
    res_missing_var = await tool.run(
        formula_name="DSCR",
        expression="ebitda / (goc_vay + lai_vay)",
        variables={"ebitda": 12000, "goc_vay": 8000},
    )
    assert res_missing_var.is_error is True
    assert "lai_vay" in res_missing_var.content["error"]

    # 3. Chặn gọi hàm bất hợp pháp (__import__, eval, open...)
    res_unsafe_call = await tool.run(
        formula_name="Attack",
        expression="__import__('os').system('echo hacked')",
    )
    assert res_unsafe_call.is_error is True
    assert "không được phép" in res_unsafe_call.content["error"].lower()

    # 4. Chặn số mũ quá lớn gây DoS
    res_pow = await tool.run(
        formula_name="Overflow Pow",
        expression="2 ** 5000",
    )
    assert res_pow.is_error is True
    assert "số mũ quá lớn" in res_pow.content["error"].lower()


# ============================================================================
# 2. Test Output Parser & Strict Citation Grounding Guardrail
# ============================================================================


def _make_memory_chunk(
    chunk_id: uuid.UUID | None = None,
    *,
    doc_title: str = "Báo cáo tài chính kiểm toán 2024.pdf",
    page_number: int = 4,
    quote: str = "Doanh thu thuần về bán hàng và cung cấp dịch vụ năm 2024 đạt 150.000.000.000 đồng.",
) -> ChunkMemoryItem:
    cid = chunk_id or uuid.uuid4()
    return ChunkMemoryItem(
        chunk_id=cid,
        content_id=uuid.uuid4(),
        doc_id=uuid.uuid4(),
        doc_title=doc_title,
        document_type="BCTC",
        source_scope="workspace",
        page_number=page_number,
        quote=quote,
        distance=0.12,
    )


def test_parser_resilient_json_extraction_and_thinking_strip():
    """Kiểm thử bóc tách JSON chuẩn, JSON trong khối ```json ``` và sau thẻ <think>...</think>."""
    valid_chunk = _make_memory_chunk()
    working_memory = {str(valid_chunk.chunk_id): valid_chunk}

    raw_response = f"""<think>
Đã tra cứu BCTC 2024 tại trang 4 và tính toán tăng trưởng doanh thu đạt 25%.
Chuẩn bị xuất JSON theo đúng định dạng yêu cầu.
</think>
Kết quả phân tích chi tiết:
```json
{{
  "final_answer": "Doanh thu thuần năm 2024 đạt **150 tỷ đồng**, tăng 25% so với năm 2023 [Báo cáo tài chính kiểm toán 2024.pdf, Trang 4].",
  "insufficient_evidence": false,
  "evidences": [
    {{
      "extracted_content": "Doanh thu thuần năm 2024 đạt 150 tỷ đồng (tăng 25%).",
      "reasoning_notes": "Trích xuất từ BCTC kiểm toán 2024 trang 4 và tính qua tool calculate.",
      "confidence_score": 0.96,
      "citations": [
        {{
          "chunk_id": "{valid_chunk.chunk_id}",
          "quote_snippet": "Doanh thu thuần về bán hàng và cung cấp dịch vụ năm 2024 đạt 150.000.000.000 đồng."
        }}
      ]
    }}
  ]
}}
```"""

    assert "<think>" not in strip_thinking_tags(raw_response)
    extracted = extract_json_object(raw_response)
    assert extracted is not None
    assert "final_answer" in extracted

    parsed = parse_agent_final_output(raw_response, working_memory)
    assert parsed.is_valid_json is True
    assert parsed.insufficient_evidence is False
    assert "150 tỷ đồng" in parsed.final_answer
    assert len(parsed.evidences) == 1
    assert parsed.evidences[0].confidence_score == 0.96
    assert len(parsed.evidences[0].citations) == 1
    assert parsed.evidences[0].citations[0].chunk_id == valid_chunk.chunk_id
    assert parsed.dropped_citation_ids == []


def test_parser_guardrail_drops_hallucinated_chunk_ids():
    """Kiểm thử Guardrail tự động loại bỏ chunk_id bịa (không nằm trong working_memory) và giữ chunk_id hợp lệ."""
    real_chunk = _make_memory_chunk(
        quote="Vốn điều lệ đăng ký trên ĐKKD là 50.000.000.000 đồng.",
        doc_title="Giấy chứng nhận ĐKKD.pdf",
    )
    fake_chunk_id_1 = str(uuid.uuid4())
    fake_chunk_id_2 = "not-a-valid-uuid"
    working_memory = {str(real_chunk.chunk_id): real_chunk}

    payload = {
        "final_answer": "Vốn điều lệ theo ĐKKD là 50 tỷ đồng [Giấy chứng nhận ĐKKD.pdf, Trang 4].",
        "insufficient_evidence": False,
        "evidences": [
            {
                "extracted_content": "Vốn điều lệ trên ĐKKD là 50 tỷ đồng.",
                "reasoning_notes": "Đối chiếu từ Giấy chứng nhận ĐKKD.",
                "confidence_score": 1.25,  # Sẽ được chuẩn hóa về <= 1.0
                "citations": [
                    # Trích dẫn hợp lệ nhưng để trống quote_snippet -> tự lấy quote từ working_memory
                    {"chunk_id": str(real_chunk.chunk_id), "quote_snippet": ""},
                    # Trích dẫn bịa UUID không có trong working_memory -> bị loại bỏ
                    {"chunk_id": fake_chunk_id_1, "quote_snippet": "Đoạn trích bịa đặt"},
                ],
            },
            {
                "extracted_content": "Bằng chứng chỉ chứa toàn chunk_id bịa đặt.",
                "reasoning_notes": "Sẽ bị loại bỏ hoàn toàn vì không còn citation hợp lệ nào.",
                "confidence_score": 0.5,
                "citations": [
                    {"chunk_id": fake_chunk_id_2, "quote_snippet": "Không có thật"},
                ],
            },
        ],
    }

    parsed = parse_agent_final_output(json.dumps(payload, ensure_ascii=False), working_memory)
    assert parsed.is_valid_json is True
    # Chỉ giữ lại Evidence 1 (vì Evidence 2 không có citation nào hợp lệ)
    assert len(parsed.evidences) == 1
    ev = parsed.evidences[0]
    assert ev.confidence_score == 1.0
    assert len(ev.citations) == 1
    assert ev.citations[0].chunk_id == real_chunk.chunk_id
    # quote_snippet rỗng tự động được điền từ working_memory
    assert ev.citations[0].quote_snippet == real_chunk.quote
    assert fake_chunk_id_1 in parsed.dropped_citation_ids
    assert fake_chunk_id_2 in parsed.dropped_citation_ids


def test_parser_plain_text_fallback_and_insufficient_detection():
    """Kiểm thử Fallback an toàn khi LLM trả về văn bản thuần không phải JSON."""
    real_chunk = _make_memory_chunk(doc_title="BCTC_2024.pdf")
    working_memory = {str(real_chunk.chunk_id): real_chunk}

    # 1. Văn bản thuần có nhắc tới tên tài liệu trong working_memory -> tự động liên kết fallback evidence
    plain_text = (
        "<think>Suy nghĩ nội bộ</think>"
        "Theo tài liệu BCTC_2024.pdf (Trang 4), doanh thu thuần của doanh nghiệp đạt 150 tỷ đồng."
    )
    parsed_fallback = parse_agent_final_output(plain_text, working_memory)
    assert parsed_fallback.is_valid_json is False
    assert "<think>" not in parsed_fallback.final_answer
    assert "150 tỷ đồng" in parsed_fallback.final_answer
    assert parsed_fallback.insufficient_evidence is False
    assert len(parsed_fallback.evidences) == 1
    assert parsed_fallback.evidences[0].citations[0].chunk_id == real_chunk.chunk_id

    # 2. Văn bản thuần báo không có thông tin -> nhận diện insufficient_evidence=True
    plain_insufficient = "Hồ sơ hiện tại không có thông tin về biên bản họp HĐQT năm 2025."
    parsed_insuff = parse_agent_final_output(plain_insufficient, working_memory)
    assert parsed_insuff.is_valid_json is False
    assert parsed_insuff.insufficient_evidence is True
    assert parsed_insuff.evidences == []


# ============================================================================
# 3. Test SearchDocumentsTool Workspace Isolation
# ============================================================================


@pytest.mark.asyncio
async def test_search_documents_tool_empty_workspace_isolation():
    """Đảm bảo khi workspace không có tài liệu khớp bộ lọc, SearchDocumentsTool trả rỗng ngay
    và không bao giờ truy vấn sang tài liệu của workspace khác.
    """
    ws_id = uuid.uuid4()

    @asynccontextmanager
    async def fake_session_factory():
        session = AsyncMock()
        mock_result = AsyncMock()
        mock_result.all = lambda: []
        session.execute = AsyncMock(return_value=mock_result)
        yield session

    tool = SearchDocumentsTool(ws_id, session_factory=fake_session_factory)
    res = await tool.run(query="vốn điều lệ", scope="workspace")
    assert res.is_error is False
    assert res.content["results"] == []
    assert res.sources == []
    assert "Không có tài liệu nào khớp bộ lọc" in res.content["message"]


# ============================================================================
# 4. Test AgentLoop Đa bước (ReAct Loop với FakeLLMGateway)
# ============================================================================


class _StubListDocumentsTool(BaseTool):
    name = "list_documents"
    description = "Stub list_documents"
    parameters = {"type": "object", "properties": {"scope": {"type": "string"}}}

    def __init__(self, doc_id: uuid.UUID):
        self.doc_id = doc_id

    async def run(self, **kwargs: Any) -> ToolResult:
        return ToolResult(
            content={
                "workspace_documents": [
                    {
                        "doc_id": str(self.doc_id),
                        "doc_title": "BCTC Kiểm toán 2024.pdf",
                        "document_type": "BCTC",
                        "page_count": 12,
                        "status": "READY",
                    }
                ],
                "knowledge_documents": [],
            }
        )


class _StubSearchDocumentsTool(BaseTool):
    name = "search_documents"
    description = "Stub search_documents"
    parameters = {"type": "object", "properties": {"query": {"type": "string"}}}

    def __init__(self, chunk_id: uuid.UUID, doc_id: uuid.UUID):
        self.chunk_id = chunk_id
        self.doc_id = doc_id

    async def run(self, **kwargs: Any) -> ToolResult:
        hit = {
            "chunk_id": str(self.chunk_id),
            "content_id": str(uuid.uuid4()),
            "doc_id": str(self.doc_id),
            "doc_title": "BCTC Kiểm toán 2024.pdf",
            "document_type": "BCTC",
            "source_scope": "workspace",
            "page_number": 5,
            "quote": "Doanh thu thuần năm 2024 đạt 150 tỷ đồng; năm 2023 đạt 120 tỷ đồng.",
            "distance": 0.11,
        }
        return ToolResult(
            content={"query": kwargs.get("query"), "total_found": 1, "results": [hit]},
            sources=[hit],
        )


@pytest.mark.asyncio
async def test_agent_loop_multistep_react_goal_reached():
    """Kịch bản 1: Gọi list_documents -> search_documents -> calculate -> trả JSON kết luận -> GOAL_REACHED."""
    run_id = uuid.uuid4()
    ws_id = uuid.uuid4()
    doc_id = uuid.uuid4()
    chunk_id = uuid.uuid4()
    hallucinated_chunk_id = uuid.uuid4()

    final_json = {
        "final_answer": (
            "Theo **BCTC Kiểm toán 2024.pdf** (Trang 5), doanh thu thuần năm 2024 đạt **150 tỷ đồng**, "
            "tăng **30 tỷ đồng** (tương đương **25%**) so với năm 2023 (120 tỷ đồng)."
        ),
        "insufficient_evidence": False,
        "evidences": [
            {
                "extracted_content": "Doanh thu thuần 2024 đạt 150 tỷ đồng, tăng 25% so với 2023 (120 tỷ đồng).",
                "reasoning_notes": "Đối chiếu trực tiếp từ BCTC Kiểm toán 2024 trang 5 và tính qua tool calculate.",
                "confidence_score": 0.98,
                "citations": [
                    {
                        "chunk_id": str(chunk_id),
                        "quote_snippet": "Doanh thu thuần năm 2024 đạt 150 tỷ đồng; năm 2023 đạt 120 tỷ đồng.",
                    },
                    {
                        "chunk_id": str(hallucinated_chunk_id),
                        "quote_snippet": "Đoạn trích bịa đặt sẽ bị Guardrail lọc bỏ.",
                    },
                ],
            }
        ],
    }

    fake_llm = FakeLLMGateway(
        [
            # Bước 0: Gọi list_documents
            ChatResult(
                content="<think>Cần xem danh mục tài liệu trước.</think>",
                tool_calls=[
                    ToolCall(id="call_list", name="list_documents", arguments={"scope": "workspace"})
                ],
                finish_reason="tool_calls",
            ),
            # Bước 1: Gọi search_documents
            ChatResult(
                content="<think>Tìm doanh thu thuần trong BCTC 2024.</think>",
                tool_calls=[
                    ToolCall(
                        id="call_search",
                        name="search_documents",
                        arguments={
                            "query": "doanh thu thuần 2024 2023",
                            "doc_id": str(doc_id),
                        },
                    )
                ],
                finish_reason="tool_calls",
            ),
            # Bước 2: Gọi calculate
            ChatResult(
                content="<think>Tính tốc độ tăng trưởng doanh thu thuần.</think>",
                tool_calls=[
                    ToolCall(
                        id="call_calc",
                        name="calculate",
                        arguments={
                            "formula_name": "Tăng trưởng doanh thu thuần 2024",
                            "expression": "(dt_2024 - dt_2023) / dt_2023 * 100",
                            "variables": {"dt_2024": 150, "dt_2023": 120},
                            "unit": "%",
                            "period": "FY2024",
                        },
                    )
                ],
                finish_reason="tool_calls",
            ),
            # Bước 3: Trả kết luận JSON cuối cùng
            FakeLLMGateway.answer(json.dumps(final_json, ensure_ascii=False)),
        ]
    )

    tools: list[BaseTool] = [
        _StubListDocumentsTool(doc_id),
        _StubSearchDocumentsTool(chunk_id, doc_id),
        CalculateTool(),
    ]
    state = AgentState.new(
        run_id,
        ws_id,
        "Phân tích biến động doanh thu thuần năm 2024 so với 2023?",
        max_steps=6,
        timeout_s=60.0,
        max_tool_calls=7,
    )

    events = [ev async for ev in AgentLoop(fake_llm, tools=tools).run(state)]

    assert state.termination == TerminationReason.GOAL_REACHED
    assert state.step == 4
    assert state.tool_calls_count == 3
    assert str(chunk_id) in state.working_memory
    assert len(state.calculations) == 1
    assert state.calculations[0].result == 25.0
    assert len(state.parsed_evidences) == 1
    # Guardrail đã lọc bỏ hallucinated_chunk_id, chỉ giữ lại chunk_id thật
    assert len(state.parsed_evidences[0].citations) == 1
    assert state.parsed_evidences[0].citations[0].chunk_id == chunk_id
    assert "150 tỷ đồng" in state.final_answer

    tool_events = [e for e in events if e.get("phase") == "tool_execution"]
    assert [e["tool"] for e in tool_events] == [
        "list_documents",
        "search_documents",
        "calculate",
    ]
    token_events = [e for e in events if e["type"] == "token"]
    assert len(token_events) == 1
    assert token_events[0]["delta"] == state.final_answer


@pytest.mark.asyncio
async def test_agent_loop_budget_exhausted_triggers_force_final_synthesis():
    """Kịch bản 2: Chạm trần max_tool_calls / max_steps -> kích hoạt Force Final Synthesis -> MAX_STEPS_EXCEEDED."""
    run_id = uuid.uuid4()
    ws_id = uuid.uuid4()
    doc_id = uuid.uuid4()
    chunk_id = uuid.uuid4()

    synth_payload = {
        "final_answer": (
            "Đã kiểm tra **BCTC Kiểm toán 2024.pdf** (doanh thu thuần 150 tỷ đồng), "
            "chưa kiểm tra kịp tờ trình thẩm định do chạm giới hạn bước điều tra."
        ),
        "insufficient_evidence": False,
        "evidences": [
            {
                "extracted_content": "Doanh thu thuần 2024 đạt 150 tỷ đồng.",
                "reasoning_notes": "Tổng hợp khi chạm trần ngân sách bước.",
                "confidence_score": 0.9,
                "citations": [
                    {
                        "chunk_id": str(chunk_id),
                        "quote_snippet": "Doanh thu thuần năm 2024 đạt 150 tỷ đồng.",
                    }
                ],
            }
        ],
    }

    fake_llm = FakeLLMGateway(
        [
            # Bước 0: Gọi list_documents
            ChatResult(
                content="",
                tool_calls=[
                    ToolCall(id="tc_1", name="list_documents", arguments={"scope": "workspace"})
                ],
                finish_reason="tool_calls",
            ),
            # Bước 1: Gọi search_documents -> chạm trần max_steps=2 / max_tool_calls=2
            ChatResult(
                content="",
                tool_calls=[
                    ToolCall(
                        id="tc_2",
                        name="search_documents",
                        arguments={"query": "doanh thu thuần"},
                    )
                ],
                finish_reason="tool_calls",
            ),
            # Lần gọi Force Final Synthesis (tools=None)
            FakeLLMGateway.answer(json.dumps(synth_payload, ensure_ascii=False)),
        ]
    )

    tools: list[BaseTool] = [
        _StubListDocumentsTool(doc_id),
        _StubSearchDocumentsTool(chunk_id, doc_id),
        CalculateTool(),
    ]
    state = AgentState.new(
        run_id,
        ws_id,
        "Đối chiếu toàn bộ hồ sơ tài chính?",
        max_steps=2,
        timeout_s=60.0,
        max_tool_calls=2,
    )

    events = [ev async for ev in AgentLoop(fake_llm, tools=tools).run(state)]

    assert state.termination == TerminationReason.MAX_STEPS_EXCEEDED
    assert state.tool_calls_count == 2
    assert state.step == 3  # 2 bước tool + 1 bước force final synthesis
    assert "chưa kiểm tra kịp" in state.final_answer
    assert len(state.parsed_evidences) == 1
    assert state.parsed_evidences[0].citations[0].chunk_id == chunk_id

    # Xác nhận sự kiện SSE force_final_synthesis đã được phát và LLM call cuối có tools=None
    assert any(e.get("phase") == "force_final_synthesis" for e in events)
    assert fake_llm.calls[-1]["tools"] is None
    assert fake_llm.calls[-1]["messages"][-1]["content"] == FORCE_FINAL_SYNTHESIS_PROMPT


@pytest.mark.asyncio
async def test_agent_loop_insufficient_evidence():
    """Kịch bản 3: Hồ sơ không có thông tin (insufficient_evidence=True) -> INSUFFICIENT_EVIDENCE."""
    run_id = uuid.uuid4()
    ws_id = uuid.uuid4()
    doc_id = uuid.uuid4()

    insufficient_json = {
        "final_answer": "Hồ sơ hiện tại không có thông tin về báo cáo kiểm toán môi trường năm 2024.",
        "insufficient_evidence": True,
        "evidences": [],
    }

    fake_llm = FakeLLMGateway(
        [
            ChatResult(
                content="",
                tool_calls=[
                    ToolCall(id="tc_1", name="list_documents", arguments={"scope": "all"})
                ],
                finish_reason="tool_calls",
            ),
            FakeLLMGateway.answer(json.dumps(insufficient_json, ensure_ascii=False)),
        ]
    )

    tools: list[BaseTool] = [_StubListDocumentsTool(doc_id)]
    state = AgentState.new(
        run_id,
        ws_id,
        "Kiểm tra báo cáo kiểm toán môi trường năm 2024?",
        max_steps=6,
        timeout_s=60.0,
        max_tool_calls=7,
    )

    events = [ev async for ev in AgentLoop(fake_llm, tools=tools).run(state)]

    assert state.termination == TerminationReason.INSUFFICIENT_EVIDENCE
    assert state.parsed_evidences == []
    assert "Hồ sơ hiện tại không có thông tin" in state.final_answer
    assert events[-1] == {"type": "token", "delta": state.final_answer}


# ============================================================================
# 5. Test InvestigationService DB Persistence (Evidence -> Citation -> CitationReference)
# ============================================================================


@pytest.mark.asyncio
async def test_investigation_service_persists_evidences_citations_and_references(
    monkeypatch: pytest.MonkeyPatch,
):
    """Kiểm thử tích hợp InvestigationService.execute_step0_for_turn:
    - Truyền bộ 3 tools vào AgentLoop
    - Lưu thành công Evidence -> Citation -> CitationReference vào CSDL trong cùng transaction
    - Đảm bảo khóa ngoại chuẩn và external_query_record_id = None.
    """
    ws_id = uuid.uuid4()
    thread_id = uuid.uuid4()
    user_id = uuid.uuid4()
    turn_id = uuid.uuid4()
    doc_id = uuid.uuid4()
    chunk_id = uuid.uuid4()

    turns_db: dict[uuid.UUID, InteractionTurn] = {
        turn_id: InteractionTurn(
            turn_id=turn_id,
            thread_id=thread_id,
            user_id=user_id,
            user_query="Tính hệ số thanh toán hiện hành năm 2024 từ BCTC?",
            status=TurnStatus.PROCESSING,
            created_at=datetime.now(UTC),
        )
    }
    runs_db: dict[uuid.UUID, InvestigationRun] = {}
    evidences_db: list[Evidence] = []
    citations_db: list[Citation] = []
    citation_refs_db: list[CitationReference] = []

    @asynccontextmanager
    async def fake_session_scope():
        yield AsyncMock()

    monkeypatch.setattr(
        "app.modules.investigation.services.investigation_service.session_scope",
        fake_session_scope,
    )

    async def fake_add_run(self, obj: InvestigationRun, *, flush: bool = True):
        if obj.run_id is None:
            obj.run_id = uuid.uuid4()
        obj.created_at = datetime.now(UTC)
        runs_db[obj.run_id] = obj
        return obj

    async def fake_get_run_or_raise(self, rid: uuid.UUID):
        return runs_db[rid]

    async def fake_update_run(self, obj: InvestigationRun, **values):
        for k, v in values.items():
            setattr(obj, k, v)
        return obj

    async def fake_get_turn_or_raise(self, tid: uuid.UUID):
        return turns_db[tid]

    async def fake_update_turn(self, obj: InteractionTurn, **values):
        for k, v in values.items():
            setattr(obj, k, v)
        return obj

    async def fake_add_evidence(self, obj: Evidence, *, flush: bool = True):
        if obj.evidence_id is None:
            obj.evidence_id = uuid.uuid4()
        evidences_db.append(obj)
        return obj

    async def fake_add_citation(self, obj: Citation, *, flush: bool = True):
        if obj.citation_id is None:
            obj.citation_id = uuid.uuid4()
        citations_db.append(obj)
        return obj

    async def fake_add_citation_ref(self, obj: CitationReference, *, flush: bool = True):
        if obj.source_id is None:
            obj.source_id = uuid.uuid4()
        citation_refs_db.append(obj)
        return obj

    monkeypatch.setattr(InvestigationRunRepository, "add", fake_add_run)
    monkeypatch.setattr(InvestigationRunRepository, "get_or_raise", fake_get_run_or_raise)
    monkeypatch.setattr(InvestigationRunRepository, "update", fake_update_run)
    monkeypatch.setattr(InteractionTurnRepository, "get_or_raise", fake_get_turn_or_raise)
    monkeypatch.setattr(InteractionTurnRepository, "update", fake_update_turn)
    monkeypatch.setattr(EvidenceRepository, "add", fake_add_evidence)
    monkeypatch.setattr(CitationRepository, "add", fake_add_citation)
    monkeypatch.setattr(CitationReferenceRepository, "add", fake_add_citation_ref)

    # Dùng bộ 3 tools với stub DB cho list_documents & search_documents + CalculateTool thật
    monkeypatch.setattr(
        "app.modules.investigation.services.investigation_service.build_default_tools",
        lambda wid: [
            _StubListDocumentsTool(doc_id),
            _StubSearchDocumentsTool(chunk_id, doc_id),
            CalculateTool(),
        ],
    )

    final_output = {
        "final_answer": "Doanh thu thuần năm 2024 đạt 150 tỷ đồng, tăng 25% so với 2023 [BCTC Kiểm toán 2024.pdf, Trang 5].",
        "insufficient_evidence": False,
        "evidences": [
            {
                "extracted_content": "Doanh thu thuần năm 2024 đạt 150 tỷ đồng (tăng 25% so với 120 tỷ đồng năm 2023).",
                "reasoning_notes": "Trích xuất từ BCTC Kiểm toán 2024 trang 5 và tính toán qua tool calculate.",
                "confidence_score": 0.95,
                "citations": [
                    {
                        "chunk_id": str(chunk_id),
                        "quote_snippet": "Doanh thu thuần năm 2024 đạt 150 tỷ đồng; năm 2023 đạt 120 tỷ đồng.",
                    }
                ],
            }
        ],
    }

    fake_llm = FakeLLMGateway(
        [
            ChatResult(
                content="",
                tool_calls=[
                    ToolCall(
                        id="c1",
                        name="search_documents",
                        arguments={"query": "doanh thu thuần 2024"},
                    ),
                    ToolCall(
                        id="c2",
                        name="calculate",
                        arguments={
                            "formula_name": "Tăng trưởng doanh thu",
                            "expression": "(150 - 120) / 120 * 100",
                        },
                    ),
                ],
                finish_reason="tool_calls",
            ),
            FakeLLMGateway.answer(json.dumps(final_output, ensure_ascii=False)),
        ]
    )

    svc = InvestigationService(llm=fake_llm)
    base_messages = build_shared_prefix_messages(
        SYSTEM_PROMPT, [], turns_db[turn_id].user_query
    )

    events = [
        ev
        async for ev in svc.execute_step0_for_turn(
            turn_id=turn_id,
            workspace_id=ws_id,
            query=turns_db[turn_id].user_query,
            base_messages=base_messages,
        )
    ]

    assert events[0]["type"] == "run_started"
    assert events[-1]["type"] == "final"
    assert events[-1]["termination"] == TerminationReason.GOAL_REACHED.value

    run_id = uuid.UUID(events[-1]["run_id"])
    assert runs_db[run_id].status == RunStatus.COMPLETED
    assert runs_db[run_id].termination_reason == TerminationReason.GOAL_REACHED
    assert runs_db[run_id].iteration_steps == 2
    assert turns_db[turn_id].status == TurnStatus.COMPLETED
    assert "150 tỷ đồng" in (turns_db[turn_id].final_answer or "")

    # Kiểm chứng 3 bảng evidences -> citations -> citation_references
    assert len(evidences_db) == 1
    ev_row = evidences_db[0]
    assert ev_row.run_id == run_id
    assert ev_row.confidence_score == 0.95
    assert "150 tỷ đồng" in ev_row.extracted_content

    assert len(citations_db) == 1
    cit_row = citations_db[0]
    assert cit_row.evidence_id == ev_row.evidence_id
    assert "150 tỷ đồng" in cit_row.quote_snippet

    assert len(citation_refs_db) == 1
    ref_row = citation_refs_db[0]
    assert ref_row.citation_id == cit_row.citation_id
    assert ref_row.document_chunk_id == chunk_id
    assert ref_row.external_query_record_id is None
