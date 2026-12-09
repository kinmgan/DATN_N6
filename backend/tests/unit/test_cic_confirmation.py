"""AI-09: agent không tự gọi CIC khi chưa được phép."""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import Settings
from app.core.exceptions import CicConfirmationRequiredError
from app.modules.external_query.services import external_query_service as svc_module
from app.modules.external_query.services.external_query_service import ExternalQueryService
from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.state import AgentState
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.investigation.tools.query_cic import CIC_NEEDS_CONFIRMATION
from tests.fakes.llm import FakeLLMGateway


@pytest.mark.parametrize(
    ("env", "flag", "expected"),
    [("dev", None, True), ("test", None, True), ("prod", None, False), ("prod", True, True), ("dev", False, False)],
)
def test_auto_fetch_default_depends_on_env(env, flag, expected):
    settings = Settings.model_construct(env=env, agent_cic_auto_fetch=flag)
    assert settings.cic_auto_fetch_enabled is expected


async def test_cache_miss_without_permission_does_not_call_cic(monkeypatch):
    monkeypatch.setattr(svc_module, "get_settings", lambda: SimpleNamespace(cic_auto_fetch_enabled=False))
    gateway = AsyncMock()
    svc = ExternalQueryService(AsyncMock(), gateway=gateway)
    svc.records.get_latest_usable_record = AsyncMock(return_value=None)

    with pytest.raises(CicConfirmationRequiredError):
        await svc.get_or_fetch_cic_for_agent(workspace_id=uuid.uuid4(), lookup_tax_code="0101", run_id=uuid.uuid4())
    gateway.cic.get_credit_report.assert_not_called()


async def test_loop_emits_confirmation_event_and_keeps_instruction_unwrapped():
    class _CicNeedsConfirm(BaseTool):
        name = "query_cic"
        description = "giả"
        parameters = {"type": "object", "properties": {}}

        async def run(self, **kwargs):
            return ToolResult(content={"status": CIC_NEEDS_CONFIRMATION, "instruction": "x"}, is_error=True)

    llm = FakeLLMGateway(
        [
            FakeLLMGateway.tool_call("query_cic"),
            FakeLLMGateway.answer('{"final_answer": "Cần xác nhận", "insufficient_evidence": true, "evidences": []}'),
        ]
    )
    state = AgentState.new(uuid.uuid4(), uuid.uuid4(), "Nhóm nợ?", max_steps=4, timeout_s=60)
    events = [ev async for ev in AgentLoop(llm, tools=[_CicNeedsConfirm()]).run(state)]

    assert any(ev.get("phase") == "cic_confirmation_required" for ev in events)
    tool_message = next(m for m in llm.calls[1]["messages"] if m["role"] == "tool")
    assert not tool_message["content"].startswith("<DU_LIEU_TAI_LIEU")


@pytest.mark.parametrize(("allowed", "expected"), [(False, "SKIPPED_NEEDS_CONFIRMATION"), (True, "FETCHED")])
async def test_workspace_prefetch_respects_the_same_flag(monkeypatch, allowed, expected):
    monkeypatch.setattr(svc_module, "get_settings", lambda: SimpleNamespace(cic_auto_fetch_enabled=allowed))
    svc = ExternalQueryService(AsyncMock(), gateway=AsyncMock())
    svc.get_workspace_context = AsyncMock(return_value=SimpleNamespace(tax_code="0101", cif_code="C1"))
    svc.records.get_latest_usable_record = AsyncMock(return_value=None)
    svc.query_cic_direct = AsyncMock()
    svc.query_t24_direct = AsyncMock()

    result = await svc.prefetch_workspace_external_sources(workspace_id=uuid.uuid4(), actor_user_id=uuid.uuid4())

    assert result == {"CIC": expected, "T24": "FETCHED"}  # T24 nội bộ vẫn kéo sẵn
    assert svc.query_cic_direct.await_count == int(allowed)
