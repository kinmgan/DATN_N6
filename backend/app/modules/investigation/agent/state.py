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

    @classmethod
    def new(cls, run_id: uuid.UUID, workspace_id: uuid.UUID, query: str, *, max_steps: int, timeout_s: float):
        return cls(run_id, workspace_id, query, max_steps, time.monotonic() + timeout_s)

    def check_limits(self) -> TerminationReason | None:
        if self.step >= self.max_steps:
            return TerminationReason.MAX_STEPS_EXCEEDED
        if time.monotonic() >= self.deadline_monotonic:
            return TerminationReason.TIMEOUT
        return None
