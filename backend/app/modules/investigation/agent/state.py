"""Trạng thái một lượt điều tra. GIỮ KHUNG - thiết kế agent sau (xem docs/ N6)."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.core.enums import TerminationReason


@dataclass
class AgentState:
    run_id: uuid.UUID
    workspace_id: uuid.UUID
    user_query: str
    max_steps: int
    deadline_monotonic: float  # NFR-001: giới hạn thời gian, dừng an toàn
    messages: list[dict[str, Any]] = field(default_factory=list)
    step: int = 0
    termination: TerminationReason | None = None
    final_answer: str = ""
    ttft_ms: float | None = None
    trace_id: str | None = None
    parent_observation_id: str | None = None

    @classmethod
    def new(
        cls,
        run_id: uuid.UUID,
        workspace_id: uuid.UUID,
        query: str,
        *,
        max_steps: int,
        timeout_s: float,
        base_messages: list[dict[str, Any]] | None = None,
        trace_id: str | None = None,
        parent_observation_id: str | None = None,
    ) -> AgentState:
        return cls(
            run_id=run_id,
            workspace_id=workspace_id,
            user_query=query,
            max_steps=max_steps,
            deadline_monotonic=time.monotonic() + timeout_s,
            messages=list(base_messages) if base_messages is not None else [],
            trace_id=trace_id,
            parent_observation_id=parent_observation_id,
        )

    def check_limits(self) -> TerminationReason | None:
        if self.step >= self.max_steps:
            return TerminationReason.MAX_STEPS_EXCEEDED
        if time.monotonic() >= self.deadline_monotonic:
            return TerminationReason.TIMEOUT
        return None
