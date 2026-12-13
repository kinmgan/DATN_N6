"""Bước lập kế hoạch: lập sau lượt đọc cẩm nang, nối tiến độ, nhắc một lần khi kết luận sớm."""

from __future__ import annotations

import json
import uuid

import pytest

from app.core.config import get_settings
from app.modules.investigation.agent.checkpoint import AgentCheckpoint, _deserialize, _serialize
from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.planner import parse_plan, render_plan
from app.modules.investigation.agent.state import AgentState
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from tests.fakes.llm import FakeLLMGateway


@pytest.fixture(autouse=True)
def _planning_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "agent_planning_enabled", True)


_FINAL = '{"final_answer": "Xong", "insufficient_evidence": false, "evidences": []}'
_PLAN = json.dumps(
    {
        "steps": [
            {"buoc": "Tính nhu cầu vốn", "muc_cam_nang": "M04 §2.1", "so_lieu": ["CP SXKD (tỷ đồng)"],
             "phep_tinh": "CP / vòng quay", "nguong": ""},
            {"buoc": "Tính hạn mức", "muc_cam_nang": "M04 §2.1", "so_lieu": [], "phep_tinh": "NC - VCSH - vay khác",
             "nguong": "POL-NED-002"},
            {"buoc": "Đọc tài sản bảo đảm", "so_lieu": ["TSBĐ"], "phep_tinh": ""},
        ]
    },
    ensure_ascii=False,
)


class _Handbook(BaseTool):
    name = "read_handbook"
    description = "tool giả"
    parameters = {"type": "object", "properties": {"section": {"type": "string"}}}

    async def run(self, **kwargs):
        return ToolResult(content={"section": kwargs.get("section"), "text": "Bước 1..."})


class _Calc(BaseTool):
    name = "calculate"
    description = "tool giả"
    parameters = {"type": "object", "properties": {"expression": {"type": "string"}}}

    async def run(self, **kwargs):
        calc = {"formula_name": kwargs.get("formula_name", "x"), "expression": "1+1", "variables": {}, "result": 2.0}
        return ToolResult(content=calc, sources=[calc])


def _state():
    return AgentState.new(
        uuid.uuid4(), uuid.uuid4(), "q", max_steps=8, timeout_s=60, max_tool_calls=12,
        base_messages=[{"role": "user", "content": "q"}],
    )


async def _run(script):
    state = _state()
    llm = FakeLLMGateway(script)
    events = [ev async for ev in AgentLoop(llm, tools=[_Handbook(), _Calc()]).run(state)]
    return state, llm, events


def test_parse_plan_accepts_fenced_json_and_drops_empty_steps():
    steps = parse_plan("```json\n" + _PLAN + "\n```")

    assert [s["buoc"] for s in steps] == ["Tính nhu cầu vốn", "Tính hạn mức", "Đọc tài sản bảo đảm"]
    assert parse_plan("không phải JSON") is None
    assert parse_plan('{"steps": [{"buoc": ""}]}') is None
    assert "2. Tính hạn mức (M04 §2.1)" in render_plan(steps)


async def test_plan_is_made_after_reading_handbook_and_followed():
    script = [
        FakeLLMGateway.tool_call("read_handbook", section="M04 §2.1"),
        FakeLLMGateway.answer(_PLAN),  # lần gọi lập kế hoạch
        FakeLLMGateway.tool_calls([("calculate", {"formula_name": "NC"}), ("calculate", {"formula_name": "HM"})]),
        FakeLLMGateway.answer(_FINAL),
    ]

    state, llm, events = await _run(script)

    assert "planning" in [ev.get("phase") for ev in events]
    plan_call = llm.calls[1]
    assert plan_call["tools"] is None
    assert "[LẬP KẾ HOẠCH THẨM ĐỊNH]" in plan_call["messages"][-1]["content"]
    assert len(state.plan_steps) == 3
    contents = [str(m.get("content")) for m in state.messages]
    assert any(c.startswith("[KẾ HOẠCH THẨM ĐỊNH]") for c in contents)
    assert any(c.startswith("[TIẾN ĐỘ KẾ HOẠCH]") and "HM = 2" in c for c in contents)
    assert state.final_answer == "Xong" and not state.plan_reminded


async def test_early_conclusion_is_reminded_once():
    script = [
        FakeLLMGateway.tool_call("read_handbook", section="M04 §2.1"),
        FakeLLMGateway.answer(_PLAN),
        FakeLLMGateway.answer('{"final_answer": "Sớm", "insufficient_evidence": false, "evidences": []}'),
        FakeLLMGateway.tool_call("calculate", formula_name="NC"),
        FakeLLMGateway.answer(_FINAL),  # vẫn thiếu 1 phép tính nhưng chỉ nhắc một lần
    ]

    state, _llm, _events = await _run(script)

    assert state.plan_reminded
    assert any(str(m.get("content")).startswith("[KẾ HOẠCH CHƯA XONG]") for m in state.messages)
    assert state.final_answer == "Xong"


async def test_unparsable_plan_keeps_old_behaviour():
    script = [
        FakeLLMGateway.tool_call("read_handbook", section="M04 §2.1"),
        FakeLLMGateway.answer("tôi sẽ tính nhu cầu vốn"),
        FakeLLMGateway.answer(_FINAL),
    ]

    state, llm, _events = await _run(script)

    assert state.plan_attempted and state.plan_steps is None
    assert state.final_answer == "Xong"
    assert not any("[LẬP KẾ HOẠCH" in str(m.get("content")) for m in state.messages)
    assert len(llm.calls) == 3


def test_plan_survives_checkpoint():
    state = _state()
    state.plan_steps = parse_plan(_PLAN)
    state.plan_attempted = True
    state.plan_reminded = True

    restored = _deserialize(_serialize(state, uuid.uuid4(), []))

    assert isinstance(restored, AgentCheckpoint)
    back = restored.to_state(max_steps=8, timeout_s=60, max_tool_calls=12)
    assert back.plan_steps == state.plan_steps and back.plan_attempted and back.plan_reminded


def test_truncated_plan_keeps_complete_steps_and_lookups():
    raw = (
        '{"steps": [{"buoc": "Tính nhu cầu vốn", "phep_tinh": "CP / VQ"}, {"buoc": "Tính hạn mức", "phep_tinh": "NC - '
    )
    steps = parse_plan(raw)
    assert [s["buoc"] for s in steps] == ["Tính nhu cầu vốn"]

    full = json.loads(_PLAN)
    full["tra_cuu"] = [{"cong_cu": "search_documents", "truy_van": "giá vốn, chi phí bán hàng 6T/2026"}]
    rendered = render_plan(parse_plan(json.dumps(full, ensure_ascii=False)))
    assert "Tra cứu (gọi song song trong một lượt):" in rendered
    assert "- search_documents: giá vốn, chi phí bán hàng 6T/2026" in rendered


async def test_planning_is_off_by_default(monkeypatch):
    monkeypatch.setattr(get_settings(), "agent_planning_enabled", False)
    script = [FakeLLMGateway.tool_call("read_handbook", section="M04 §2.1"), FakeLLMGateway.answer(_FINAL)]

    state, llm, events = await _run(script)

    assert "planning" not in [ev.get("phase") for ev in events]
    assert not state.plan_attempted and len(llm.calls) == 2
