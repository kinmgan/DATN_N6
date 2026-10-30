"""Vòng lặp agent (ReAct / tool-calling). GIỮ KHUNG - thiết kế sau.

Hợp đồng với service: `AgentLoop.run(state)` là async generator phát các sự kiện dict
(`{"type": "step"|"token"|"evidence"|"final", ...}`); service chuyển chúng thành SSE và lưu DB.
Khung bên dưới chỉ để nối dây end-to-end (SSE chạy được); thay bằng logic thật.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from app.core.enums import TerminationReason
from app.infrastructure.llm_gateway import LLMGateway
from app.modules.investigation.agent.state import AgentState
from app.modules.investigation.tools.base_tool import BaseTool


class AgentLoop:
    def __init__(self, llm: LLMGateway, tools: list[BaseTool] | None = None):
        self.llm = llm
        self.tools = {t.name: t for t in (tools or [])}

    async def run(self, state: AgentState) -> AsyncIterator[dict[str, Any]]:
        # TODO(ban): while True: check_limits -> llm.chat(tools=...) -> chạy tool -> ghi evidence/citation.
        yield {"type": "step", "step": 0, "message": "Agent chưa được cài đặt (stub)"}
        state.termination = TerminationReason.INSUFFICIENT_EVIDENCE
        yield {"type": "final", "answer": "Agent chưa được cài đặt.", "termination": state.termination.value}
