"""Unit test vòng lặp agent với `allowed_fields` (sinh section thẩm định, Phase 3).

Dùng FakeLLMGateway: LLM trả kết luận JSON ngay (không gọi tool) để kiểm tra
`state.parsed_fields` / `state.fields_invalid` và việc chat (không `allowed_fields`) không đổi.
"""

from __future__ import annotations

import json
import uuid

import pytest

from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.state import (
    AgentState,
    ChunkMemoryItem,
    FieldSpec,
)
from app.modules.investigation.tools.calculate import CalculateTool
from tests.fakes.llm import FakeLLMGateway

REVENUE = FieldSpec(code="revenue", name="Doanh thu thuần", layout="PERIOD", data_type="NUMBER")


def _state(allowed: list[FieldSpec] | None, chunk: ChunkMemoryItem) -> AgentState:
    state = AgentState.new(
        uuid.uuid4(),
        uuid.uuid4(),
        "Doanh thu thuần năm 2025?",
        max_steps=6,
        timeout_s=60.0,
        max_tool_calls=7,
    )
    state.working_memory[str(chunk.chunk_id)] = chunk
    state.allowed_fields = allowed
    return state


def _chunk() -> ChunkMemoryItem:
    return ChunkMemoryItem(
        chunk_id=uuid.uuid4(),
        content_id=uuid.uuid4(),
        doc_id=uuid.uuid4(),
        doc_title="BCTC 2025",
        document_type="BCTC",
        source_scope="workspace",
        page_number=1,
        quote="Doanh thu thuần năm 2025 là 1234.5 tỷ đồng.",
    )


@pytest.mark.asyncio
async def test_loop_collects_fields_when_allowed():
    chunk = _chunk()
    payload = {
        "final_answer": "Doanh thu 2025 đạt 1234.5 tỷ đồng [1].",
        "evidences": [],
        "fields": [
            {
                "code": "revenue",
                "period": "2025",
                "value": "1234.5",
                "citations": [{"chunk_id": str(chunk.chunk_id), "quote_snippet": "1234.5 tỷ đồng"}],
            }
        ],
    }
    llm = FakeLLMGateway([FakeLLMGateway.answer(json.dumps(payload, ensure_ascii=False))])
    state = _state([REVENUE], chunk)

    [ev async for ev in AgentLoop(llm, tools=[CalculateTool()]).run(state)]

    assert state.fields_invalid is False
    assert len(state.parsed_fields) == 1
    assert state.parsed_fields[0].period == "2025"
    assert state.parsed_fields[0].evidence is not None
    # Evidence của ô không nằm trong evidence nhận xét (lưu riêng ở bước hoàn tất lượt)
    assert state.parsed_evidences == []


@pytest.mark.asyncio
async def test_loop_marks_fields_invalid_when_key_missing_and_does_not_repair_without_tool_calls():
    chunk = _chunk()
    payload = {"final_answer": "Chưa rõ.", "evidences": []}
    llm = FakeLLMGateway([FakeLLMGateway.answer(json.dumps(payload, ensure_ascii=False))])
    state = _state([REVENUE], chunk)

    [ev async for ev in AgentLoop(llm, tools=[CalculateTool()]).run(state)]

    assert state.fields_invalid is True
    assert state.parsed_fields == []
    # Chưa gọi tool nên không có nhịp sửa JSON: đúng 1 lần gọi LLM
    assert len(llm.calls) == 1


@pytest.mark.asyncio
async def test_chat_loop_leaves_fields_untouched():
    chunk = _chunk()
    payload = {
        "final_answer": "Doanh thu 2025 đạt 1234.5 tỷ đồng [1].",
        "evidences": [],
        "fields": [{"code": "revenue", "period": "2025", "value": "1", "citations": []}],
    }
    llm = FakeLLMGateway([FakeLLMGateway.answer(json.dumps(payload, ensure_ascii=False))])
    state = _state(None, chunk)

    [ev async for ev in AgentLoop(llm, tools=[CalculateTool()]).run(state)]

    assert state.parsed_fields == []
    assert state.fields_invalid is False


def test_budget_timeout_is_passed_to_llm_call():
    state = AgentState(
        run_id=uuid.uuid4(), workspace_id=uuid.uuid4(), user_query="q", max_steps=1, deadline_monotonic=0.0
    )
    assert "timeout" not in AgentLoop._build_llm_kwargs(state, name="step")

    state.llm_step_timeout_s = 240.0
    assert AgentLoop._build_llm_kwargs(state, name="step")["timeout"] == 240.0


@pytest.mark.asyncio
async def test_force_final_synthesis_asks_for_fields_and_repairs_once():
    chunk = _chunk()
    without_fields = {"final_answer": "Doanh thu 2025 tăng [1].", "insufficient_evidence": False, "evidences": []}
    with_fields = {
        **without_fields,
        "fields": [
            {
                "code": "revenue",
                "period": "2025",
                "value": "1234.5",
                "citations": [{"chunk_id": str(chunk.chunk_id), "quote_snippet": "1234.5 tỷ đồng"}],
            }
        ],
    }
    llm = FakeLLMGateway(
        [
            FakeLLMGateway.answer(json.dumps(without_fields, ensure_ascii=False)),
            FakeLLMGateway.answer(json.dumps(with_fields, ensure_ascii=False)),
        ]
    )
    state = _state([REVENUE], chunk)
    state.step = state.max_steps  # chạm trần: đi thẳng vào tổng hợp cưỡng bức
    state.messages = [{"role": "user", "content": "Doanh thu thuần năm 2025?"}]

    [ev async for ev in AgentLoop(llm, tools=[CalculateTool()]).run(state)]

    assert len(llm.calls) == 2
    # Cả câu nhắc tổng hợp lẫn câu nhắc sửa đều nêu danh sách ô
    assert all("code=`revenue`" in call["messages"][-1]["content"] for call in llm.calls)
    assert state.fields_invalid is False
    assert [f.period for f in state.parsed_fields] == ["2025"]


@pytest.mark.asyncio
async def test_force_final_synthesis_in_chat_has_no_field_instruction_or_repair():
    chunk = _chunk()
    llm = FakeLLMGateway([FakeLLMGateway.answer('{"final_answer": "Xong.", "evidences": []}')])
    state = _state(None, chunk)
    state.step = state.max_steps
    state.messages = [{"role": "user", "content": "Doanh thu thuần năm 2025?"}]

    [ev async for ev in AgentLoop(llm, tools=[CalculateTool()]).run(state)]

    assert len(llm.calls) == 1
    assert "TRÍCH XUẤT TỪNG Ô" not in llm.calls[0]["messages"][-1]["content"]
