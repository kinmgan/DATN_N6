from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC
from typing import Any

from app.core.config import get_settings
from app.core.enums import RunStatus, TerminationReason
from app.infrastructure.database import session_scope
from app.infrastructure.llm_gateway import LLMGateway, get_llm_gateway
from app.infrastructure.observability import get_telemetry
from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.state import AgentState
from app.modules.investigation.models import InvestigationRun
from app.modules.investigation.repositories.investigation_repository import InvestigationRunRepository


class InvestigationService:
    """Quản lý vòng đời run: tạo -> chạy agent (stream) -> chốt trạng thái.

    Dùng `session_scope()` cho từng bước NGẮN thay vì giữ 1 session suốt stream SSE.
    """

    def __init__(self, llm: LLMGateway | None = None):
        self.llm = llm or get_llm_gateway()

    async def start_run(self) -> uuid.UUID:
        s = get_settings()
        async with session_scope() as session:
            run = await InvestigationRunRepository(session).add(
                InvestigationRun(model_name=s.llm_model, model_params={"temperature": s.llm_temperature, "top_p": s.llm_top_p})
            )
            return run.run_id

    async def finish_run(
        self, run_id: uuid.UUID, status: RunStatus, termination: TerminationReason | None, steps: int
    ) -> None:
        from datetime import datetime

        async with session_scope() as session:
            repo = InvestigationRunRepository(session)
            run = await repo.get_or_raise(run_id)
            await repo.update(
                run,
                status=status,
                termination_reason=termination,
                iteration_steps=steps,
                completed_at=datetime.now(UTC),
            )

    async def stream(
        self, *, workspace_id: uuid.UUID, user_id: uuid.UUID, thread_id: uuid.UUID, query: str
    ) -> AsyncIterator[dict[str, Any]]:
        """Phát sự kiện cho SSE. TODO(ban): tạo InteractionTurn (conversation service), liên kết run_id,
        lưu evidence/citation, cập nhật turn.final_answer/status."""
        s = get_settings()
        run_id = await self.start_run()
        trace = get_telemetry().trace(
            "investigation", user_id=str(user_id), session_id=str(thread_id), input=query,
            metadata={"run_id": str(run_id), "workspace_id": str(workspace_id)},
        )
        state = AgentState.new(run_id, workspace_id, query, max_steps=s.agent_max_steps, timeout_s=s.agent_timeout_seconds)
        yield {"type": "run_started", "run_id": str(run_id)}
        status = RunStatus.COMPLETED
        try:
            async for ev in AgentLoop(self.llm).run(state):
                yield ev
        except Exception:
            status = RunStatus.FAILED
            state.termination = TerminationReason.SYSTEM_CRASH
            yield {"type": "error", "message": "Lỗi hệ thống trong quá trình điều tra"}
            raise
        finally:
            await self.finish_run(run_id, status, state.termination, state.step)
            trace.update(output=state.termination.value if state.termination else None)
