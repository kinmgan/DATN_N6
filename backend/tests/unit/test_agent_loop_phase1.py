"""Unit tests cho Phase 1 — Agent Harness MVP & Enhance Tools (5 Tools, Polymorphic Citations, LOS Header, DB Persistence)."""

from __future__ import annotations

import json
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from unittest.mock import AsyncMock

import pytest

from app.core.enums import RunStatus, TerminationReason, TurnStatus
from app.infrastructure.external.schemas import CicReport, T24Account, T24Transaction
from app.infrastructure.llm_gateway.types import ChatResult, ToolCall
from app.modules.conversation.models import InteractionTurn
from app.modules.conversation.repositories.conversation_repository import (
    InteractionTurnRepository,
)
from app.modules.credit.models import Company, CreditApplication
from app.modules.external_query.services.external_query_service import (
    AgentCicResult,
    AgentT24Result,
    ExternalQueryService,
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
    format_workspace_context_header,
)
from app.modules.investigation.agent.state import (
    AgentState,
    ChunkMemoryItem,
    ExternalRecordMemoryItem,
    ParsedCitation,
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
from app.modules.investigation.tools import build_default_tools
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.investigation.tools.calculate import CalculateTool
from app.modules.investigation.tools.query_cic import QueryCicTool
from app.modules.investigation.tools.query_t24 import QueryT24Tool
from app.modules.investigation.tools.search_documents import (
    SearchDocumentsTool,
    _expand_query_for_embedding,
    _extract_search_keywords,
    _strip_accents,
)
from app.modules.investigation.tools.search_knowledge import SearchKnowledgeTool
from app.modules.knowledge.models import DocumentChunk
from app.modules.knowledge.repositories.knowledge_repository import ChunkHit
from app.modules.workspace.models import Workspace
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

    # 5. Truyền nhầm unit/period phi số vào variables -> báo lỗi kèm hướng dẫn tự sửa
    res_non_numeric_var = await tool.run(
        formula_name="Hệ số thanh toán hiện hành",
        expression="ts_nh / no_nh",
        variables={"ts_nh": 2000, "no_nh": 1000, "unit": "lần", "period": "2025"},
    )
    assert res_non_numeric_var.is_error is True
    assert "variables" in res_non_numeric_var.content["error"].lower()
    assert "unit" in res_non_numeric_var.content["error"].lower()

    # 6. Biểu thức ghép chữ tiếng Việt 'và' -> báo lỗi cú pháp kèm hướng dẫn gọi nhiều lần
    res_bad_syntax = await tool.run(
        formula_name="Hệ số thanh toán 2024 và 2025",
        expression="(ts_2025 / no_2025) và (ts_2024 / no_2024)",
        variables={"ts_2025": 2000, "no_2025": 1000, "ts_2024": 1800, "no_2024": 900},
    )
    assert res_bad_syntax.is_error is True
    assert "lỗi cú pháp" in res_bad_syntax.content["error"].lower()
    assert "calculate" in res_bad_syntax.content["error"].lower()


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
    res = await tool.run(query="vốn điều lệ")
    assert res.is_error is False
    assert res.content["scope"] == "workspace"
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


# ============================================================================
# 6. Test Phase 1 Enhance Tools (CIC, T24, Polymorphic XOR Citations, Smart Keyword, 5-Tool E2E)
# ============================================================================


@pytest.mark.asyncio
async def test_query_cic_and_t24_tools_with_audit_recording_and_identity_guardrail(
    monkeypatch: pytest.MonkeyPatch,
):
    """Kiểm thử QueryCicTool & QueryT24Tool:
    - Tự động lấy tax_code / cif_code của Workspace khi bỏ trống
    - Ghi bản ghi kiểm toán vào ExternalQueryService.get_or_fetch_*_for_agent(run_id=...)
    - Trả external_query_record_id trong sources
    - Chặn truy vấn khi truyền tax_code / cif_code của doanh nghiệp khác (Guardrail UC-05a)
    - Tự động đổi sang cif_code nếu LLM truyền tax_code của chính doanh nghiệp vào QueryT24Tool.
    """
    ws_id = uuid.uuid4()
    run_id = uuid.uuid4()
    company_id = uuid.uuid4()

    company = Company(
        company_id=company_id,
        company_name="Công ty Cổ phần Thép Hoà Bình",
        tax_code="0101234567",
        cif_code="CIF000001",
        charter_capital=Decimal("250000000000"),
    )

    @asynccontextmanager
    async def fake_session_factory():
        session = AsyncMock()
        session.scalar = AsyncMock(return_value=company)
        yield session

    recorded_queries: list[dict[str, Any]] = []

    async def fake_get_or_fetch_cic(self, *, workspace_id, lookup_tax_code, run_id):
        report = await self.gateway.cic.get_credit_report(lookup_tax_code)
        rec_id = uuid.uuid4()
        recorded_queries.append(
            {"record_id": rec_id, "system_code": "CIC", "lookup_key": lookup_tax_code, "run_id": run_id}
        )
        return AgentCicResult(
            record_id=rec_id,
            payload=report.model_dump(mode="json"),
            queried_at=datetime(2026, 9, 30, tzinfo=UTC),
            response_status="SUCCESS",
            is_cached=False,
        )

    async def fake_get_or_fetch_t24(
        self, *, workspace_id, lookup_cif, run_id, start_date=None, end_date=None
    ):
        accounts = await self.gateway.t24.get_accounts(lookup_cif, start=None, end=None)
        rec_id = uuid.uuid4()
        recorded_queries.append(
            {"record_id": rec_id, "system_code": "T24", "lookup_key": lookup_cif, "run_id": run_id}
        )
        return AgentT24Result(
            record_id=rec_id,
            accounts=[a.model_dump(mode="json") for a in accounts],
            summary={"account_count": len(accounts)},
            queried_at=datetime(2026, 9, 30, tzinfo=UTC),
            response_status="SUCCESS",
            is_cached=False,
        )

    monkeypatch.setattr(ExternalQueryService, "get_or_fetch_cic_for_agent", fake_get_or_fetch_cic)
    monkeypatch.setattr(ExternalQueryService, "get_or_fetch_t24_for_agent", fake_get_or_fetch_t24)

    fake_gateway = AsyncMock()
    fake_gateway.cic.get_credit_report = AsyncMock(
        return_value=CicReport(
            tax_code="0101234567",
            credit_score=720,
            risk_group="1",
            as_of=date(2026, 1, 15),
            debts=[{"lender": "Vietcombank", "balance": 90000000000, "group": "1"}],
            credit_rating="A-",
            total_outstanding_debt_vnd=210_000_000_000,
        )
    )
    fake_gateway.t24.get_accounts = AsyncMock(
        return_value=[
            T24Account(
                account_no="0011000000001",
                cif_code="CIF000001",
                currency="VND",
                balance=Decimal("12500000000.00"),
                transactions=[
                    T24Transaction(
                        date=date(2025, 12, 10),
                        amount=Decimal("45000000000.00"),
                        direction="CREDIT",
                        description="Thu tiền bán thép",
                    )
                ],
                credit_turnover_12m="130000000000.00",
                overdue_days=0,
            )
        ]
    )

    cic_tool = QueryCicTool(
        ws_id,
        run_id=run_id,
        gateway=fake_gateway,
        session_factory=fake_session_factory,
    )
    t24_tool = QueryT24Tool(
        ws_id,
        run_id=run_id,
        gateway=fake_gateway,
        session_factory=fake_session_factory,
    )

    # 1. QueryCicTool tự động lấy tax_code của Workspace & ghi bản ghi kiểm toán
    res_cic = await cic_tool.run()
    assert res_cic.is_error is False
    assert res_cic.content["tax_code"] == "0101234567"
    assert res_cic.content["report"]["credit_score"] == 720
    assert len(res_cic.sources) == 1
    cic_rec_id = res_cic.sources[0]["external_query_record_id"]
    assert cic_rec_id == str(recorded_queries[0]["record_id"])
    assert recorded_queries[0]["system_code"] == "CIC"
    assert recorded_queries[0]["run_id"] == run_id
    assert "720" in res_cic.sources[0]["summary_quote"]

    # 2. QueryCicTool chặn truy vấn tax_code của doanh nghiệp khác (Guardrail UC-05a)
    res_cic_blocked = await cic_tool.run(tax_code="0309876543")
    assert res_cic_blocked.is_error is True
    assert "không khớp với doanh nghiệp" in res_cic_blocked.content["error"]
    assert len(recorded_queries) == 1  # Không được phép gọi ra ngoài hay ghi record

    # 3. QueryT24Tool tự động chuyển tax_code của chính công ty sang cif_code & ghi kiểm toán
    res_t24 = await t24_tool.run(
        cif_code="0101234567",
        start_date="2025-01-01",
        end_date="2025-12-31",
    )
    assert res_t24.is_error is False
    assert res_t24.content["cif_code"] == "CIF000001"
    assert res_t24.content["summary"]["account_count"] == 1
    assert len(res_t24.sources) == 1
    t24_rec_id = res_t24.sources[0]["external_query_record_id"]
    assert t24_rec_id == str(recorded_queries[1]["record_id"])
    assert recorded_queries[1]["system_code"] == "T24"
    assert recorded_queries[1]["lookup_key"] == "CIF000001"

    # 4. QueryT24Tool chặn cif_code của công ty khác và chặn khoảng ngày ngược
    res_t24_blocked = await t24_tool.run(cif_code="CIF000002")
    assert res_t24_blocked.is_error is True
    assert "không khớp với doanh nghiệp" in res_t24_blocked.content["error"]

    res_t24_bad_dates = await t24_tool.run(
        start_date="2025-12-31",
        end_date="2025-01-01",
    )
    assert res_t24_bad_dates.is_error is True
    assert "Khoảng thời gian không hợp lệ" in res_t24_bad_dates.content["error"]


def test_parser_polymorphic_citations_chunk_xor_external_record():
    """Kiểm thử Output Parser & Guardrail đa hình:
    - Ràng buộc XOR của ParsedCitation (đúng 1 trong chunk_id hoặc external_query_record_id)
    - Phân giải đồng thời chunk_id (working_memory) và record_id (external_records)
    - Hỗ trợ alias hệ thống ("CIC", "T24") và cross-check khi LLM điền nhầm record_id vào ô chunk_id
    - Loại bỏ mọi record_id / chunk_id bịa đặt không có trong bộ nhớ phiên.
    """
    # 1. Kiểm tra ràng buộc XOR trực tiếp trên ParsedCitation
    with pytest.raises(ValueError, match="đúng 1 trong 2 trường"):
        ParsedCitation(quote_snippet="Lỗi cả 2 đều None", chunk_id=None, external_query_record_id=None)

    with pytest.raises(ValueError, match="đúng 1 trong 2 trường"):
        ParsedCitation(
            quote_snippet="Lỗi cả 2 đều khác None",
            chunk_id=uuid.uuid4(),
            external_query_record_id=uuid.uuid4(),
        )

    # 2. Kiểm tra parse_agent_final_output với cả working_memory và external_records
    bctc_chunk = _make_memory_chunk(
        doc_title="Báo cáo tài chính 2025",
        page_number=8,
        quote="Tổng dư nợ vay ngân hàng khai báo trên BCTC là 150.000.000.000 đồng.",
    )
    cic_record_id = uuid.uuid4()
    t24_record_id = uuid.uuid4()
    fake_record_id = uuid.uuid4()

    working_memory = {str(bctc_chunk.chunk_id): bctc_chunk}
    external_records = {
        str(cic_record_id): ExternalRecordMemoryItem(
            record_id=cic_record_id,
            system_code="CIC",
            lookup_key="0101234567",
            summary_quote="Báo cáo CIC (MST 0101234567): Điểm tín dụng 720, Nhóm nợ 1, Tổng dư nợ 210,000,000,000 VND.",
        ),
        str(t24_record_id): ExternalRecordMemoryItem(
            record_id=t24_record_id,
            system_code="T24",
            lookup_key="CIF000001",
            summary_quote="Dữ liệu Core Banking T24 (CIF CIF000001): Doanh số ghi Có 12T 130,000,000,000 VND.",
        ),
    }

    payload = {
        "final_answer": "Dư nợ trên CIC là 210 tỷ đồng, cao hơn 60 tỷ đồng so với BCTC (150 tỷ đồng).",
        "insufficient_evidence": False,
        "evidences": [
            {
                "extracted_content": "Chênh lệch dư nợ vay giữa CIC (210 tỷ) và BCTC 2025 (150 tỷ) là 60 tỷ đồng.",
                "reasoning_notes": "Đối chiếu chéo BCTC trang 8 và báo cáo CIC/T24.",
                "confidence_score": 0.97,
                "citations": [
                    # Nguồn 1: chunk_id hợp lệ từ tài liệu BCTC
                    {
                        "chunk_id": str(bctc_chunk.chunk_id),
                        "quote_snippet": bctc_chunk.quote,
                    },
                    # Nguồn 2: record_id hợp lệ từ CIC (để trống quote_snippet -> tự điền summary_quote)
                    {
                        "record_id": str(cic_record_id),
                        "quote_snippet": "",
                    },
                    # Nguồn 3: LLM đặt nhầm alias "T24" vào ô chunk_id -> cross-check tự chuyển sang external_query_record_id
                    {
                        "chunk_id": "T24",
                        "quote_snippet": "",
                    },
                    # Nguồn 4: record_id bịa đặt -> bị Guardrail loại bỏ
                    {
                        "record_id": str(fake_record_id),
                        "quote_snippet": "Bản ghi CIC bịa đặt",
                    },
                ],
            }
        ],
    }

    parsed = parse_agent_final_output(
        json.dumps(payload, ensure_ascii=False),
        working_memory,
        external_records=external_records,
    )

    assert parsed.is_valid_json is True
    assert str(fake_record_id) in parsed.dropped_citation_ids
    assert len(parsed.evidences) == 1
    cits = parsed.evidences[0].citations
    assert len(cits) == 3

    # Citation 0: Tài liệu BCTC (chunk_id != None, external_query_record_id is None)
    assert cits[0].chunk_id == bctc_chunk.chunk_id
    assert cits[0].external_query_record_id is None

    # Citation 1: Bản ghi CIC (chunk_id is None, external_query_record_id == cic_record_id)
    assert cits[1].chunk_id is None
    assert cits[1].external_query_record_id == cic_record_id
    assert "210,000,000,000 VND" in cits[1].quote_snippet

    # Citation 2: Bản ghi T24 phân giải từ alias "T24" đặt trong ô chunk_id
    assert cits[2].chunk_id is None
    assert cits[2].external_query_record_id == t24_record_id
    assert "130,000,000,000 VND" in cits[2].quote_snippet


@pytest.mark.asyncio
async def test_search_documents_smart_keyword_fallback_tokenized():
    """Kiểm thử Smart Keyword Fallback trong SearchDocumentsTool:
    - Khi câu query dài gồm nhiều từ khóa không khớp nguyên cụm ILIKE và embedding=None,
      _keyword_fallback_search tự động tách từ khóa (loại bỏ hư từ tiếng Việt) và xếp hạng
      trả về đúng chunk có nhiều từ khóa khớp nhất.
    """
    ws_id = uuid.uuid4()
    content_id = uuid.uuid4()
    chunk_best_id = uuid.uuid4()
    chunk_partial_id = uuid.uuid4()

    # Kiểm tra hàm tách từ khóa loại bỏ hư từ tiếng Việt
    keywords = _extract_search_keywords(
        "Kiểm tra vốn điều lệ thực góp của chủ sở hữu trong năm 2025 là bao nhiêu?"
    )
    assert "vốn" in keywords
    assert "điều" in keywords
    assert "lệ" in keywords
    assert "thực" in keywords
    assert "góp" in keywords
    assert "2025" in keywords
    assert "của" not in keywords
    assert "bao" not in keywords
    assert "nhiêu" not in keywords

    chunk_partial = DocumentChunk(
        chunk_id=chunk_partial_id,
        content_id=content_id,
        page_number=1,
        paragraph_index=0,
        chunk_text="Doanh thu thuần năm 2025 đạt 520 tỷ đồng.",
    )
    chunk_best = DocumentChunk(
        chunk_id=chunk_best_id,
        content_id=content_id,
        page_number=12,
        paragraph_index=0,
        chunk_text=(
            "Thuyết minh Vốn chủ sở hữu: Vốn điều lệ đăng ký là 250 tỷ VND, tuy nhiên "
            "Vốn góp thực tế của chủ sở hữu tại ngày 31/12/2025 là 180.000.000.000 đồng (180 tỷ VND)."
        ),
    )

    class _FakeScalarsResult:
        def __init__(self, items: list[DocumentChunk]):
            self._items = items

        def all(self) -> list[DocumentChunk]:
            return self._items

    session = AsyncMock()
    # Lần gọi scalars thứ 1 (khớp nguyên chuỗi dài) trả về rỗng; lần gọi thứ 2 (tách từ khóa) trả về 2 ứng viên
    session.scalars = AsyncMock(
        side_effect=[
            _FakeScalarsResult([]),
            _FakeScalarsResult([chunk_partial, chunk_best]),
        ]
    )

    tool = SearchDocumentsTool(ws_id)
    ranked = await tool._keyword_fallback_search(
        session,
        query="Kiểm tra vốn điều lệ thực góp của chủ sở hữu năm 2025 là bao nhiêu",
        content_ids=[content_id],
        exclude_chunk_ids=set(),
        limit=2,
    )

    assert len(ranked) == 2
    # Chunk trang 12 chứa nhiều từ khóa ("vốn", "điều", "lệ", "thực", "góp", "chủ", "sở", "hữu", "2025")
    # phải được xếp hạng lên vị trí số 1 dù có page_number lớn hơn chunk_partial (trang 1)
    assert ranked[0].chunk_id == chunk_best_id
    assert ranked[1].chunk_id == chunk_partial_id


def test_search_documents_accounting_query_expansion_and_hybrid_rescue():
    """Kiểm thử Query Expansion cho khoản mục kế toán (VD: 'trái phiếu') và cơ chế Hybrid Rescue:
    - Mở rộng query 'trái phiếu' kèm thuật ngữ Thông tư 200 ('đầu tư nắm giữ đến ngày đáo hạn'...)
    - Khi Vector Search trả về đủ top_k chunk nhiễu (distance > 0.5) không chứa từ khóa,
      _merge_hybrid_hits vẫn đẩy chunk khớp từ khóa (kể cả chunk mất dấu tiếng Việt 'trai phieu') lên đầu.
    """
    expanded = _expand_query_for_embedding("trái phiếu")
    assert "trái phiếu" in expanded
    assert "đầu tư nắm giữ đến ngày đáo hạn" in expanded
    assert _strip_accents("Đầu tư nắm giữ đến ngày đáo hạn") == "Dau tu nam giu den ngay dao han"

    content_id = uuid.uuid4()
    noisy_chunks = [
        ChunkHit(
            chunk=DocumentChunk(
                chunk_id=uuid.uuid4(),
                content_id=content_id,
                page_number=9 + i,
                paragraph_index=0,
                chunk_text="Luu chuyen tien thuan tu hoat dong tai chinh 279.222.800.993",
            ),
            distance=0.54 + i * 0.01,
        )
        for i in range(5)
    ]
    bond_chunk = DocumentChunk(
        chunk_id=uuid.uuid4(),
        content_id=content_id,
        page_number=24,
        paragraph_index=2,
        chunk_text=(
            "Thuyet minh 5.2 - Dau tu nam giu den ngay dao han: "
            "Trai phieu Ngan hang TMCP Cong thuong Viet Nam (VietinBank) menh gia 5.000.000.000 VND, "
            "ky han 7 nam, lai suat 8,5%/nam."
        ),
    )

    merged = SearchDocumentsTool._merge_hybrid_hits(
        vector_hits=noisy_chunks,
        keyword_chunks=[bond_chunk],
        query="trái phiếu",
        top_k=5,
    )
    assert len(merged) == 5
    # Chunk thuyết minh trái phiếu (dù bị mất dấu thành 'Trai phieu') được ưu tiên đẩy lên vị trí đầu tiên
    assert merged[0].chunk.chunk_id == bond_chunk.chunk_id


class _StubQueryCicTool(BaseTool):
    name = "query_cic"
    description = "Stub query_cic"
    parameters = {"type": "object", "properties": {"tax_code": {"type": "string"}}}

    def __init__(self, record_id: uuid.UUID):
        self.record_id = record_id

    async def run(self, **kwargs: Any) -> ToolResult:
        quote = (
            "Báo cáo CIC (MST 0101234567): Điểm tín dụng 720 (Hạng A-), Nhóm nợ 1, "
            "Tổng dư nợ 210,000,000,000 VND."
        )
        src = {
            "external_query_record_id": str(self.record_id),
            "record_id": str(self.record_id),
            "system_code": "CIC",
            "lookup_key": "0101234567",
            "summary_quote": quote,
            "response_status": "SUCCESS",
        }
        return ToolResult(
            content={
                "record_id": str(self.record_id),
                "system_code": "CIC",
                "tax_code": "0101234567",
                "report": {
                    "credit_score": 720,
                    "risk_group": "1",
                    "total_outstanding_debt_vnd": 210_000_000_000,
                },
            },
            sources=[src],
        )


class _StubQueryT24Tool(BaseTool):
    name = "query_t24"
    description = "Stub query_t24"
    parameters = {"type": "object", "properties": {"cif_code": {"type": "string"}}}

    def __init__(self, record_id: uuid.UUID):
        self.record_id = record_id

    async def run(self, **kwargs: Any) -> ToolResult:
        quote = (
            "Dữ liệu Core Banking T24 (CIF CIF000001): 1 tài khoản, Tổng số dư 12,500,000,000 VND, "
            "Doanh số ghi Có 12T 130,000,000,000 VND, Số ngày quá hạn 0."
        )
        src = {
            "external_query_record_id": str(self.record_id),
            "record_id": str(self.record_id),
            "system_code": "T24",
            "lookup_key": "CIF000001",
            "summary_quote": quote,
            "response_status": "SUCCESS",
        }
        return ToolResult(
            content={
                "record_id": str(self.record_id),
                "system_code": "T24",
                "cif_code": "CIF000001",
                "summary": {"account_count": 1, "total_balance": "12500000000.00"},
            },
            sources=[src],
        )


@pytest.mark.asyncio
async def test_agent_loop_and_service_end_to_end_with_5_tools_and_polymorphic_db_persistence(
    monkeypatch: pytest.MonkeyPatch,
):
    """Kịch bản đối chiếu chéo đa nguồn (5 Tools + LOS Header + Lưu CitationReference đa hình):
    - Bơm Workspace Context Header (LOS) vào state.messages[0]['content']
    - Gọi search_documents (dư nợ BCTC 150 tỷ, sinh chunk_id)
    - Gọi query_cic (dư nợ CIC 210 tỷ, sinh cic_record_id)
    - Gọi calculate (210 - 150 = 60 tỷ)
    - complete_run_and_turn() lưu xuống DB cả 2 dòng CitationReference:
      + 1 dòng có document_chunk_id != None, external_query_record_id = None
      + 1 dòng có document_chunk_id = None, external_query_record_id != None.
    """
    ws_id = uuid.UUID("e19f2cac-ffeb-4940-b7f4-4927658ba9c7")
    app_id = uuid.UUID("11111111-1111-4111-8111-111111111111")
    company_id = uuid.UUID("a9c6d1d4-9e61-4046-a831-53169f3bece1")
    thread_id = uuid.uuid4()
    user_id = uuid.uuid4()
    turn_id = uuid.uuid4()
    doc_id = uuid.uuid4()
    bctc_chunk_id = uuid.uuid4()
    cic_record_id = uuid.uuid4()
    t24_record_id = uuid.uuid4()

    ws_entity = Workspace(
        workspace_id=ws_id,
        credit_application_id=app_id,
    )
    app_entity = CreditApplication(
        application_id=app_id,
        company_id=company_id,
        requested_amount=Decimal("80000000000"),
        currency="VND",
        loan_term_months=36,
        facility_type="hạn mức",
        has_collateral=True,
        loan_purpose="Bổ sung vốn lưu động mua phôi thép",
    )
    company_entity = Company(
        company_id=company_id,
        company_name="Công ty Cổ phần Thép Hoà Bình",
        company_type="CP",
        tax_code="0101234567",
        cif_code="CIF000001",
        charter_capital=Decimal("250000000000"),
        legal_representative="Nguyễn Văn An",
        industry="Sản xuất kim loại",
    )
    expected_los_header = format_workspace_context_header(ws_entity, app_entity, company_entity)
    assert "Công ty Cổ phần Thép Hoà Bình" in expected_los_header
    assert "0101234567" in expected_los_header
    assert "CIF000001" in expected_los_header

    turns_db: dict[uuid.UUID, InteractionTurn] = {
        turn_id: InteractionTurn(
            turn_id=turn_id,
            thread_id=thread_id,
            user_id=user_id,
            user_query="Đối chiếu tổng dư nợ vay trên BCTC 2025 với báo cáo CIC của Thép Hoà Bình?",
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
    monkeypatch.setattr(
        InvestigationService,
        "load_workspace_context_header",
        AsyncMock(return_value=expected_los_header),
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

    captured_run_ids: list[uuid.UUID | None] = []

    def fake_build_5_tools(wid: uuid.UUID, *, run_id: uuid.UUID | None = None) -> list[BaseTool]:
        captured_run_ids.append(run_id)
        return [
            _StubListDocumentsTool(doc_id),
            _StubSearchDocumentsTool(bctc_chunk_id, doc_id),
            _StubQueryCicTool(cic_record_id),
            _StubQueryT24Tool(t24_record_id),
            CalculateTool(),
        ]

    monkeypatch.setattr(
        "app.modules.investigation.services.investigation_service.build_default_tools",
        fake_build_5_tools,
    )

    final_output = {
        "final_answer": (
            "Tổng dư nợ vay trên hệ thống CIC của **Công ty Cổ phần Thép Hoà Bình** là **210 tỷ đồng**, "
            "cao hơn **60 tỷ đồng** so với số liệu tự khai trên BCTC 2025 (**150 tỷ đồng**)."
        ),
        "insufficient_evidence": False,
        "evidences": [
            {
                "extracted_content": (
                    "Chênh lệch dư nợ vay giữa CIC (210 tỷ đồng) và BCTC 2025 (150 tỷ đồng) là 60 tỷ đồng."
                ),
                "reasoning_notes": "Đối chiếu BCTC 2025 với báo cáo CIC (MST 0101234567) và tính qua calculate.",
                "confidence_score": 0.99,
                "citations": [
                    {
                        "chunk_id": str(bctc_chunk_id),
                        "quote_snippet": "Tổng dư nợ vay ngân hàng khai báo trên BCTC là 150 tỷ đồng.",
                    },
                    {
                        "record_id": str(cic_record_id),
                        "quote_snippet": "Báo cáo CIC (MST 0101234567): Tổng dư nợ 210,000,000,000 VND.",
                    },
                ],
            }
        ],
    }

    fake_llm = FakeLLMGateway(
        [
            ChatResult(
                content="<think>Tra cứu dư nợ trên BCTC 2025 và báo cáo CIC theo MST 0101234567.</think>",
                tool_calls=[
                    ToolCall(
                        id="call_search",
                        name="search_documents",
                        arguments={"query": "tổng dư nợ vay ngân hàng BCTC 2025"},
                    ),
                    ToolCall(
                        id="call_cic",
                        name="query_cic",
                        arguments={"tax_code": "0101234567"},
                    ),
                ],
                finish_reason="tool_calls",
            ),
            ChatResult(
                content="<think>Tính chênh lệch dư nợ giữa CIC (210 tỷ) và BCTC (150 tỷ).</think>",
                tool_calls=[
                    ToolCall(
                        id="call_calc",
                        name="calculate",
                        arguments={
                            "formula_name": "Chênh lệch dư nợ CIC vs BCTC",
                            "expression": "du_no_cic - du_no_bctc",
                            "variables": {"du_no_cic": 210, "du_no_bctc": 150},
                            "unit": "tỷ VND",
                        },
                    )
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
    assert captured_run_ids == [run_id]

    # Xác nhận LOS Header đã được gắn vào message system của LLM
    sys_msg_content = fake_llm.calls[0]["messages"][0]["content"]
    assert "### [THÔNG TIN HỒ SƠ TÍN DỤNG HIỆN TẠI (HỆ THỐNG LOS)]" in sys_msg_content
    assert "Công ty Cổ phần Thép Hoà Bình" in sys_msg_content
    assert "0101234567" in sys_msg_content
    assert len(fake_llm.calls[0]["tools"]) == 5

    # Xác nhận lưu DB đa hình: 1 Evidence -> 2 Citations -> 2 CitationReferences (1 chunk XOR 1 external record)
    assert len(evidences_db) == 1
    assert len(citations_db) == 2
    assert len(citation_refs_db) == 2

    ref_chunk = next(r for r in citation_refs_db if r.document_chunk_id is not None)
    ref_ext = next(r for r in citation_refs_db if r.external_query_record_id is not None)

    assert ref_chunk.document_chunk_id == bctc_chunk_id
    assert ref_chunk.external_query_record_id is None

    assert ref_ext.external_query_record_id == cic_record_id
    assert ref_ext.document_chunk_id is None

    # Xác nhận sự kiện SSE final trả về TurnOut có trường evidences đã được làm giàu (UC-07)
    final_turn_payload = events[-1]["turn"]
    assert len(final_turn_payload["evidences"]) == 1
    ev_payload = final_turn_payload["evidences"][0]
    assert ev_payload["confidence_score"] == 0.99
    assert len(ev_payload["citations"]) == 2
    cit_types = {c["source_type"] for c in ev_payload["citations"]}
    assert cit_types == {"DOCUMENT_CHUNK", "EXTERNAL_RECORD"}


# ============================================================================
# 10. Test Tách biệt `search_documents` (Workspace) & `search_knowledge` (KB)
# ============================================================================


def test_build_default_tools_splits_documents_and_knowledge():
    """Đảm bảo `build_default_tools` trả về đủ 7 tool với `search_documents` và `search_knowledge` tách biệt."""
    tools = build_default_tools(uuid.uuid4())
    tool_map = {t.name: t for t in tools}

    assert len(tools) == 7
    assert set(tool_map.keys()) == {
        "list_documents",
        "search_documents",
        "search_knowledge",
        "query_cic",
        "query_t24",
        "calculate",
        "read_handbook",
    }

    doc_props = tool_map["search_documents"].parameters["properties"]
    kb_props = tool_map["search_knowledge"].parameters["properties"]

    assert "scope" not in doc_props
    assert "scope" not in kb_props
    assert "category" in kb_props
    assert "doc_id" in doc_props
    assert "doc_id" in kb_props


@pytest.mark.asyncio
async def test_search_knowledge_tool_empty_and_validation():
    """Kiểm thử validate đầu vào và trường hợp Kho tri thức trống trong `SearchKnowledgeTool`."""

    @asynccontextmanager
    async def fake_session_factory():
        session = AsyncMock()
        mock_result = AsyncMock()
        mock_result.all = lambda: []
        session.execute = AsyncMock(return_value=mock_result)
        yield session

    tool = SearchKnowledgeTool(session_factory=fake_session_factory)

    err_empty = await tool.run(query="   ")
    assert err_empty.is_error is True

    err_uuid = await tool.run(query="Điều 5 LTV", doc_id="not-a-uuid")
    assert err_uuid.is_error is True

    res = await tool.run(query="Điều 5 điều kiện cấp tín dụng", category="Chính sách nội bộ")
    assert res.is_error is False
    assert res.content["scope"] == "knowledge"
    assert res.content["results"] == []
    assert res.sources == []


@pytest.mark.asyncio
async def test_search_knowledge_tool_returns_knowledge_chunks_without_accounting_expansion(monkeypatch):
    """Kiểm thử `SearchKnowledgeTool`:
    - Trả về `source_scope="knowledge"` và nạp đúng `sources`.
    - KHÔNG mở rộng thuật ngữ kế toán BCTC (Thông tư 200) khi tìm kiếm trong Kho tri thức.
    """
    content_id = uuid.uuid4()
    doc_id = uuid.uuid4()
    chunk_id = uuid.uuid4()

    class _FakeRow:
        def __init__(self) -> None:
            self.content_id = content_id
            self.doc_id = doc_id
            self.doc_title = "Quy định tín dụng nội bộ 2026"
            self.category_title = "Chính sách nội bộ"

    class _FakeScalarsResult:
        def __init__(self, items: list[DocumentChunk]) -> None:
            self._items = items

        def all(self) -> list[DocumentChunk]:
            return self._items

    kb_chunk = DocumentChunk(
        chunk_id=chunk_id,
        content_id=content_id,
        page_number=5,
        paragraph_index=1,
        chunk_text="Điều 5. Trần LTV tối đa đối với bất động sản là 70% và tỷ lệ vốn góp thực tế tối thiểu 60%.",
    )

    @asynccontextmanager
    async def fake_session_factory():
        session = AsyncMock()
        mock_exec = AsyncMock()
        mock_exec.all = lambda: [_FakeRow()]
        session.execute = AsyncMock(return_value=mock_exec)
        session.scalars = AsyncMock(return_value=_FakeScalarsResult([kb_chunk]))
        yield session

    captured_vector_queries: list[str] = []

    class _FakeKnowledgeService:
        def __init__(self, session: Any, *, embedder: Any = None) -> None:
            self.session = session

        async def search(self, query: str, *, content_ids: list[uuid.UUID], top_k: int) -> list[ChunkHit]:
            captured_vector_queries.append(query)
            return [ChunkHit(chunk=kb_chunk, distance=0.25)]

    monkeypatch.setattr(
        "app.modules.investigation.tools.hybrid_search.KnowledgeService",
        _FakeKnowledgeService,
    )

    tool = SearchKnowledgeTool(session_factory=fake_session_factory)
    # Dùng cụm có trigger 'vốn điều lệ' để kiểm chứng KHÔNG bị mở rộng thuật ngữ BCTC
    res = await tool.run(query="Điều 5 vốn điều lệ tối thiểu")

    assert res.is_error is False
    assert res.content["scope"] == "knowledge"
    assert res.content["total_found"] == 1
    assert captured_vector_queries == ["Điều 5 vốn điều lệ tối thiểu"]
    assert res.sources[0]["chunk_id"] == str(chunk_id)
    assert res.sources[0]["source_scope"] == "knowledge"
    assert res.sources[0]["document_type"] == "Chính sách nội bộ"


@pytest.mark.asyncio
async def test_agent_loop_ingests_both_search_documents_and_search_knowledge():
    """Đảm bảo AgentLoop nạp bằng chứng từ cả `search_documents` và `search_knowledge`
    vào `working_memory` với đúng `source_scope` và vượt qua guardrail trích dẫn.
    """
    ws_chunk_id = uuid.uuid4()
    ws_doc_id = uuid.uuid4()
    kb_chunk_id = uuid.uuid4()
    kb_doc_id = uuid.uuid4()

    class _StubSearchKnowledgeTool(BaseTool):
        name = "search_knowledge"
        description = "Stub search_knowledge"
        parameters = {"type": "object", "properties": {"query": {"type": "string"}}}

        async def run(self, **kwargs: Any) -> ToolResult:
            item = {
                "chunk_id": str(kb_chunk_id),
                "content_id": str(uuid.uuid4()),
                "doc_id": str(kb_doc_id),
                "doc_title": "Quy định tín dụng nội bộ",
                "document_type": "Chính sách nội bộ",
                "source_scope": "knowledge",
                "page_number": 4,
                "quote": "Điều 5. Yêu cầu vốn góp thực tế tối thiểu đạt 70% vốn điều lệ đăng ký.",
                "distance": 0.2,
            }
            return ToolResult(
                content={"query": kwargs.get("query", ""), "scope": "knowledge", "total_found": 1, "results": [item]},
                sources=[item],
            )

    final_payload = {
        "final_answer": (
            "Vốn điều lệ thực góp là 180 tỷ [BCTC Kiểm toán 2024.pdf, Trang 12], "
            "đối chiếu theo quy định nội bộ yêu cầu tối thiểu 70% [Quy định tín dụng nội bộ, Trang 4]."
        ),
        "insufficient_evidence": False,
        "evidences": [
            {
                "extracted_content": "Đối chiếu vốn góp thực tế với quy định nội bộ.",
                "reasoning_notes": "Đạt yêu cầu tối thiểu theo Điều 5.",
                "confidence_score": 0.96,
                "citations": [
                    {
                        "chunk_id": str(ws_chunk_id),
                        "quote_snippet": "Vốn điều lệ thực góp tại ngày 31/12/2024: 180 tỷ đồng.",
                    },
                    {
                        "chunk_id": str(kb_chunk_id),
                        "quote_snippet": "Điều 5. Yêu cầu vốn góp thực tế tối thiểu đạt 70% vốn điều lệ đăng ký.",
                    },
                ],
            }
        ],
    }

    fake_llm = FakeLLMGateway(
        [
            FakeLLMGateway.tool_calls(
                [
                    ("search_documents", {"query": "vốn điều lệ thực góp"}),
                    ("search_knowledge", {"query": "Điều 5 vốn góp thực tế tối thiểu"}),
                ]
            ),
            FakeLLMGateway.answer(json.dumps(final_payload, ensure_ascii=False)),
        ]
    )

    loop = AgentLoop(
        llm=fake_llm,
        tools=[
            _StubSearchDocumentsTool(ws_chunk_id, ws_doc_id),
            _StubSearchKnowledgeTool(),
        ],
    )
    state = AgentState.new(
        uuid.uuid4(),
        uuid.uuid4(),
        "Kiểm tra vốn góp thực tế có đạt quy định nội bộ không?",
        max_steps=6,
        timeout_s=60.0,
        max_tool_calls=7,
    )

    events = [ev async for ev in loop.run(state)]
    tool_msgs = [ev["message"] for ev in events if ev.get("type") == "step" and ev.get("phase") == "tool_execution"]

    assert state.termination == TerminationReason.GOAL_REACHED
    assert "Đang tra cứu quy định và kho tri thức nội bộ..." in tool_msgs
    assert state.working_memory[str(ws_chunk_id)].source_scope == "workspace"
    assert state.working_memory[str(kb_chunk_id)].source_scope == "knowledge"
    assert len(state.parsed_evidences) == 1
    assert {c.chunk_id for c in state.parsed_evidences[0].citations} == {ws_chunk_id, kb_chunk_id}


