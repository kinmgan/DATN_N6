"""Checkpoint trạng thái agent trên Redis để một lượt điều tra có thể chạy tiếp (AI-03).

- Chỉ lưu ở ranh giới bước: mọi `tool_calls` trong `messages` đều đã có kết quả.
- Redis lỗi hoặc chậm thì bỏ qua, lượt hỏi vẫn chạy bình thường.
- Nội dung chứa dữ liệu hồ sơ: giữ trong TTL ngắn và không ghi vào log.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from typing import Any

from app.core.config import get_settings
from app.infrastructure.redis import get_redis
from app.modules.investigation.agent.state import (
    AgentState,
    CalculationMemoryItem,
    ChunkMemoryItem,
    ExternalRecordMemoryItem,
)

logger = logging.getLogger(__name__)

CHECKPOINT_VERSION = 1
_KEY_PREFIX = "agent:ckpt:"
_REDIS_TIMEOUT_SECONDS = 1.0


@dataclass
class AgentCheckpoint:
    run_id: uuid.UUID
    workspace_id: uuid.UUID
    turn_id: uuid.UUID
    user_query: str
    messages: list[dict[str, Any]]
    step: int
    tool_calls_count: int
    calculate_calls: int = 0
    plan_steps: list[dict[str, Any]] | None = None
    plan_attempted: bool = False
    plan_reminded: bool = False
    working_memory: dict[str, ChunkMemoryItem] = field(default_factory=dict)
    external_records: dict[str, ExternalRecordMemoryItem] = field(default_factory=dict)
    calculations: list[CalculationMemoryItem] = field(default_factory=list)
    steps_log: list[dict[str, Any]] = field(default_factory=list)

    @property
    def needs_cic_confirmation(self) -> bool:
        return any(ev.get("phase") == "cic_confirmation_required" for ev in self.steps_log)

    def to_state(
        self,
        *,
        max_steps: int,
        timeout_s: float,
        max_tool_calls: int,
        trace_id: str | None = None,
        parent_observation_id: str | None = None,
    ) -> AgentState:
        """Dựng lại `AgentState`: giữ số bước và số lần gọi tool đã dùng, tính lại hạn thời gian."""
        state = AgentState.new(
            self.run_id,
            self.workspace_id,
            self.user_query,
            max_steps=max_steps,
            timeout_s=timeout_s,
            max_tool_calls=max_tool_calls,
            base_messages=self.messages,
            trace_id=trace_id,
            parent_observation_id=parent_observation_id,
        )
        state.step = self.step
        state.tool_calls_count = self.tool_calls_count
        state.calculate_calls = self.calculate_calls
        state.plan_steps = self.plan_steps
        state.plan_attempted = self.plan_attempted
        state.plan_reminded = self.plan_reminded
        state.working_memory = dict(self.working_memory)
        state.external_records = dict(self.external_records)
        state.calculations = list(self.calculations)
        return state


def _key(run_id: uuid.UUID) -> str:
    return f"{_KEY_PREFIX}{run_id}"


def _serialize(state: AgentState, turn_id: uuid.UUID, steps_log: Sequence[dict[str, Any]]) -> str:
    return json.dumps(
        {
            "version": CHECKPOINT_VERSION,
            "run_id": state.run_id,
            "workspace_id": state.workspace_id,
            "turn_id": turn_id,
            "user_query": state.user_query,
            "messages": state.messages,
            "step": state.step,
            "tool_calls_count": state.tool_calls_count,
            "calculate_calls": state.calculate_calls,
            "plan_steps": state.plan_steps,
            "plan_attempted": state.plan_attempted,
            "plan_reminded": state.plan_reminded,
            "working_memory": {k: asdict(v) for k, v in state.working_memory.items()},
            "external_records": {k: asdict(v) for k, v in state.external_records.items()},
            "calculations": [asdict(c) for c in state.calculations],
            "steps_log": list(steps_log),
        },
        ensure_ascii=False,
        default=str,  # UUID
    )


def _deserialize(raw: str) -> AgentCheckpoint | None:
    data = json.loads(raw)
    if data.get("version") != CHECKPOINT_VERSION:
        return None
    return AgentCheckpoint(
        run_id=uuid.UUID(data["run_id"]),
        workspace_id=uuid.UUID(data["workspace_id"]),
        turn_id=uuid.UUID(data["turn_id"]),
        user_query=data["user_query"],
        messages=data["messages"],
        step=data["step"],
        tool_calls_count=data["tool_calls_count"],
        calculate_calls=data.get("calculate_calls", 0),
        plan_steps=data.get("plan_steps"),
        plan_attempted=data.get("plan_attempted", False),
        plan_reminded=data.get("plan_reminded", False),
        working_memory={
            k: ChunkMemoryItem(
                **{
                    **v,
                    "chunk_id": uuid.UUID(v["chunk_id"]),
                    "content_id": uuid.UUID(v["content_id"]),
                    "doc_id": uuid.UUID(v["doc_id"]),
                }
            )
            for k, v in data["working_memory"].items()
        },
        external_records={
            k: ExternalRecordMemoryItem(**{**v, "record_id": uuid.UUID(v["record_id"])})
            for k, v in data["external_records"].items()
        },
        calculations=[CalculationMemoryItem(**c) for c in data["calculations"]],
        steps_log=data["steps_log"],
    )


async def save_checkpoint(
    state: AgentState,
    *,
    turn_id: uuid.UUID,
    steps_log: Sequence[dict[str, Any]] = (),
) -> None:
    ttl = get_settings().agent_checkpoint_ttl_seconds
    if ttl <= 0:
        return
    try:
        await asyncio.wait_for(
            get_redis().set(_key(state.run_id), _serialize(state, turn_id, steps_log), ex=ttl),
            timeout=_REDIS_TIMEOUT_SECONDS,
        )
    except Exception as exc:  # noqa: BLE001 - checkpoint là tính năng phụ
        logger.warning(
            "agent_checkpoint_save_failed",
            extra={"run_id": str(state.run_id), "error": type(exc).__name__},
        )


async def load_checkpoint(run_id: uuid.UUID) -> AgentCheckpoint | None:
    if get_settings().agent_checkpoint_ttl_seconds <= 0:
        return None
    try:
        raw = await asyncio.wait_for(get_redis().get(_key(run_id)), timeout=_REDIS_TIMEOUT_SECONDS)
        return _deserialize(raw) if raw else None
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "agent_checkpoint_load_failed",
            extra={"run_id": str(run_id), "error": type(exc).__name__},
        )
        return None


async def delete_checkpoint(run_id: uuid.UUID) -> None:
    if get_settings().agent_checkpoint_ttl_seconds <= 0:
        return
    try:
        await asyncio.wait_for(get_redis().delete(_key(run_id)), timeout=_REDIS_TIMEOUT_SECONDS)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "agent_checkpoint_delete_failed",
            extra={"run_id": str(run_id), "error": type(exc).__name__},
        )


async def has_checkpoints(run_ids: Sequence[uuid.UUID]) -> set[uuid.UUID]:
    """Trả về các run còn checkpoint (một lần gọi Redis cho cả thread)."""
    if not run_ids or get_settings().agent_checkpoint_ttl_seconds <= 0:
        return set()
    try:
        values = await asyncio.wait_for(
            get_redis().mget([_key(r) for r in run_ids]), timeout=_REDIS_TIMEOUT_SECONDS
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("agent_checkpoint_lookup_failed", extra={"error": type(exc).__name__})
        return set()
    return {run_id for run_id, value in zip(run_ids, values, strict=True) if value}
