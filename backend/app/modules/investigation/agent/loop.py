"""Vòng lặp agent (ReAct / tool-calling) — Bước 0 (Thinking 0) cho Tuần 7.

Hợp đồng với service: `AgentLoop.run(state)` là async generator phát các sự kiện dict
(`{"type": "step"|"token", ...}`); `InvestigationService` chuyển chúng thành SSE,
đồng bộ trạng thái DB (`InvestigationRun` + `InteractionTurn`) và phát sự kiện `final`.
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from typing import Any

from app.core.enums import TerminationReason
from app.infrastructure.llm_gateway import LLMGateway
from app.modules.investigation.agent.prompts import (
    SYSTEM_PROMPT,
    build_shared_prefix_messages,
)
from app.modules.investigation.agent.state import AgentState
from app.modules.investigation.tools.base_tool import BaseTool


class AgentLoop:
    def __init__(self, llm: LLMGateway, tools: list[BaseTool] | None = None):
        self.llm = llm
        self.tools = {t.name: t for t in (tools or [])}

    async def run(self, state: AgentState) -> AsyncIterator[dict[str, Any]]:
        """Thực thi Bước 0 (Call 2) với SharedPrefixPrompt và chủ động dừng sau Bước 0 (Tuần 7)."""
        limit_reason = state.check_limits()
        if limit_reason is not None:
            state.termination = limit_reason
            return

        if not state.messages:
            state.messages = build_shared_prefix_messages(
                SYSTEM_PROMPT, [], state.user_query
            )

        yield {
            "type": "step",
            "step": 0,
            "phase": "thinking_step_0",
            "message": "Bước 0: Đang suy luận và phân tích yêu cầu với mô hình AI...",
        }

        collected_chunks: list[str] = []
        t_start = time.perf_counter()

        llm_kwargs: dict[str, Any] = {"enable_thinking": True}
        if state.trace_id:
            llm_kwargs["trace_id"] = state.trace_id
            llm_kwargs["name"] = "agent_step_0_call_2"
            if state.parent_observation_id:
                llm_kwargs["parent_observation_id"] = state.parent_observation_id

        try:
            if hasattr(self.llm, "stream"):
                try:
                    async for chunk in self.llm.stream(state.messages, **llm_kwargs):
                        if chunk.delta:
                            if state.ttft_ms is None:
                                state.ttft_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
                            collected_chunks.append(chunk.delta)
                            state.final_answer = "".join(collected_chunks).strip()
                            yield {"type": "token", "delta": chunk.delta}
                except NotImplementedError:
                    res = await self.llm.chat(state.messages, **llm_kwargs)
                    if res.content:
                        state.ttft_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
                        collected_chunks.append(res.content)
                        state.final_answer = "".join(collected_chunks).strip()
                        yield {"type": "token", "delta": res.content}
            else:
                res = await self.llm.chat(state.messages, **llm_kwargs)
                if res.content:
                    state.ttft_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
                    collected_chunks.append(res.content)
                    state.final_answer = "".join(collected_chunks).strip()
                    yield {"type": "token", "delta": res.content}
        finally:
            state.final_answer = "".join(collected_chunks).strip()

        # Chốt chặn Bước 0 (Week 7 Stop Condition): không gọi Tool, dừng ngay sau Bước 0
        state.step = 1
        state.termination = TerminationReason.ANSWERED_FROM_CONTEXT
