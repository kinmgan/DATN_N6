from __future__ import annotations

import asyncio
import inspect
import uuid
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime
from typing import Any

import anyio
from sqlalchemy import select

from app.core.config import get_settings
from app.core.enums import RunStatus, TerminationReason, TurnStatus
from app.infrastructure.database import session_scope
from app.infrastructure.llm_gateway import LLMGateway, get_llm_gateway
from app.infrastructure.observability import get_telemetry
from app.modules.conversation.dtos.conversation import TurnOut
from app.modules.conversation.models import InteractionTurn
from app.modules.conversation.repositories.conversation_repository import InteractionTurnRepository
from app.modules.credit.models import Company, CreditApplication
from app.modules.investigation.agent.loop import AgentLoop
from app.modules.investigation.agent.prompts import (
    SYSTEM_PROMPT,
    build_shared_prefix_messages,
    build_system_prompt_with_workspace,
    format_workspace_context_header,
)
from app.modules.investigation.agent.state import AgentState, ParsedEvidence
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
from app.modules.investigation.tools import BaseTool, build_default_tools
from app.modules.workspace.models import Workspace

CANCELED_ANSWER_SUFFIX = "*(Đã dừng phản hồi theo yêu cầu)*"


async def load_workspace_context_header(workspace_id: uuid.UUID) -> str | None:
    """Truy vấn nhẹ `Workspace` -> `CreditApplication` -> `Company` và sinh khối LOS Header.

    Bọc `try/except` an toàn: nếu trong môi trường unit test dùng `workspace_id` giả (không có
    bản ghi trong DB) hoặc `session_scope` là mock -> trả về `None` nhẹ nhàng, không làm gãy luồng test.
    """
    try:
        async with session_scope() as session:
            stmt = (
                select(Workspace, CreditApplication, Company)
                .join(
                    CreditApplication,
                    Workspace.credit_application_id == CreditApplication.application_id,
                )
                .join(Company, CreditApplication.company_id == Company.company_id)
                .where(Workspace.workspace_id == workspace_id)
            )
            result = await session.execute(stmt)
            if result is None:
                return None
            row = result.first()
            if inspect.isawaitable(row):
                row = await row
            if row is None:
                return None
            ws, app, company = row
            if (
                not isinstance(ws, Workspace)
                or not isinstance(app, CreditApplication)
                or not isinstance(company, Company)
            ):
                return None
            return format_workspace_context_header(ws, app, company)
    except Exception:
        return None


def _inject_workspace_header_into_messages(
    messages: list[dict[str, Any]],
    workspace_header: str | None,
    user_query: str,
) -> None:
    """Gắn `workspace_header` vào cuối message `system` (`messages[0]`) mà không gây trùng lặp."""
    if not messages:
        sys_prompt = build_system_prompt_with_workspace(workspace_header)
        messages.extend(build_shared_prefix_messages(sys_prompt, [], user_query))
        return

    if not workspace_header:
        return

    first_msg = messages[0]
    if first_msg.get("role") == "system":
        current_content = str(first_msg.get("content") or SYSTEM_PROMPT)
        first_msg["content"] = build_system_prompt_with_workspace(
            workspace_header,
            base_system_prompt=current_content,
        )
    else:
        messages.insert(
            0,
            {
                "role": "system",
                "content": build_system_prompt_with_workspace(workspace_header),
            },
        )


def _init_default_tools(
    workspace_id: uuid.UUID,
    *,
    run_id: uuid.UUID | None = None,
) -> list[BaseTool]:
    """Khởi tạo bộ công cụ mặc định kèm `run_id`, tương thích ngược với stub 1 tham số trong unit test."""
    try:
        return build_default_tools(workspace_id, run_id=run_id)
    except TypeError:
        return build_default_tools(workspace_id)


class InvestigationService:
    """Quản lý vòng đời run: tạo -> chạy agent (stream) -> chốt trạng thái.

    Dùng `session_scope()` cho từng bước NGẮN thay vì giữ 1 session suốt stream SSE.
    """

    def __init__(self, llm: LLMGateway | None = None):
        self.llm = llm or get_llm_gateway()

    async def load_workspace_context_header(self, workspace_id: uuid.UUID) -> str | None:
        """Truy vấn nhẹ thông tin LOS (`Workspace` -> `CreditApplication` -> `Company`) theo `workspace_id`."""
        return await load_workspace_context_header(workspace_id)

    async def start_run(self) -> uuid.UUID:
        s = get_settings()
        async with session_scope() as session:
            run = await InvestigationRunRepository(session).add(
                InvestigationRun(
                    status=RunStatus.RUNNING,
                    model_name=s.llm_model,
                    model_params={"temperature": s.llm_temperature, "top_p": s.llm_top_p},
                )
            )
            return run.run_id

    async def start_run_for_turn(self, turn_id: uuid.UUID) -> uuid.UUID:
        """Tạo `InvestigationRun(RUNNING)` và gán `turn.investigation_run_id = run.run_id` trong 1 transaction."""
        s = get_settings()
        async with session_scope() as session:
            run_repo = InvestigationRunRepository(session)
            turn_repo = InteractionTurnRepository(session)

            run = await run_repo.add(
                InvestigationRun(
                    status=RunStatus.RUNNING,
                    model_name=s.llm_model,
                    model_params={"temperature": s.llm_temperature, "top_p": s.llm_top_p},
                )
            )
            turn = await turn_repo.get_or_raise(turn_id)
            await turn_repo.update(turn, investigation_run_id=run.run_id)
            return run.run_id

    async def complete_run_and_turn(
        self,
        *,
        run_id: uuid.UUID,
        turn_id: uuid.UUID,
        final_answer: str,
        termination: TerminationReason,
        steps: int,
        evidences: Sequence[ParsedEvidence] | None = None,
    ) -> InteractionTurn:
        """Chốt `InvestigationRun(COMPLETED)`, lưu bằng chứng (`Evidence` -> `Citation` -> `CitationReference`)
        và đồng bộ `InteractionTurn(COMPLETED)` trong 1 transaction.
        """
        async with session_scope() as session:
            run_repo = InvestigationRunRepository(session)
            turn_repo = InteractionTurnRepository(session)

            run = await run_repo.get_or_raise(run_id)
            await run_repo.update(
                run,
                status=RunStatus.COMPLETED,
                termination_reason=termination,
                iteration_steps=steps,
                completed_at=datetime.now(UTC),
            )

            if evidences:
                evidence_repo = EvidenceRepository(session)
                citation_repo = CitationRepository(session)
                citation_ref_repo = CitationReferenceRepository(session)

                for ev_item in evidences:
                    if not ev_item.citations:
                        continue
                    evidence = Evidence(
                        evidence_id=uuid.uuid4(),
                        run_id=run_id,
                        extracted_content=ev_item.extracted_content,
                        reasoning_notes=ev_item.reasoning_notes,
                        confidence_score=ev_item.confidence_score,
                    )
                    evidence = await evidence_repo.add(evidence, flush=True)
                    ev_id = evidence.evidence_id or uuid.uuid4()

                    for cit_item in ev_item.citations:
                        # Đảm bảo tuân thủ CHECK (num_nonnulls(document_chunk_id, external_query_record_id) = 1)
                        has_chunk = cit_item.chunk_id is not None
                        has_ext = cit_item.external_query_record_id is not None
                        if has_chunk == has_ext:
                            continue

                        citation = Citation(
                            citation_id=uuid.uuid4(),
                            evidence_id=ev_id,
                            quote_snippet=cit_item.quote_snippet,
                        )
                        citation = await citation_repo.add(citation, flush=True)
                        cit_id = citation.citation_id or uuid.uuid4()

                        citation_ref = CitationReference(
                            source_id=uuid.uuid4(),
                            citation_id=cit_id,
                            document_chunk_id=cit_item.chunk_id if has_chunk else None,
                            external_query_record_id=(
                                cit_item.external_query_record_id if has_ext else None
                            ),
                        )
                        await citation_ref_repo.add(citation_ref, flush=True)

            turn = await turn_repo.get_or_raise(turn_id)
            if turn.status != TurnStatus.CANCELED:
                await turn_repo.update(
                    turn,
                    final_answer=final_answer,
                    status=TurnStatus.COMPLETED,
                )
            return turn

    async def cancel_run_and_turn(
        self,
        *,
        run_id: uuid.UUID | None,
        turn_id: uuid.UUID,
        partial_answer: str = "",
        steps: int | None = None,
    ) -> None:
        """Đồng bộ trạng thái `CANCELED` cho cả `InteractionTurn` và `InvestigationRun`."""
        async with session_scope() as session:
            turn_repo = InteractionTurnRepository(session)
            turn = await turn_repo.get(turn_id)
            if turn is not None:
                cleaned = partial_answer.strip()
                if cleaned:
                    answer_text = (
                        cleaned
                        if CANCELED_ANSWER_SUFFIX in cleaned
                        else f"{cleaned}\n\n{CANCELED_ANSWER_SUFFIX}"
                    )
                else:
                    answer_text = turn.final_answer or CANCELED_ANSWER_SUFFIX
                await turn_repo.update(
                    turn,
                    status=TurnStatus.CANCELED,
                    final_answer=answer_text,
                )

            target_run_id = run_id or (turn.investigation_run_id if turn is not None else None)
            if target_run_id is not None:
                run_repo = InvestigationRunRepository(session)
                run = await run_repo.get(target_run_id)
                if run is not None:
                    update_fields: dict[str, Any] = {
                        "status": RunStatus.CANCELED,
                        "termination_reason": TerminationReason.USER_ABORTED,
                        "completed_at": datetime.now(UTC),
                    }
                    if steps is not None:
                        update_fields["iteration_steps"] = steps
                    await run_repo.update(run, **update_fields)

    async def fail_run_and_turn(
        self,
        *,
        run_id: uuid.UUID | None,
        turn_id: uuid.UUID,
        steps: int | None = None,
    ) -> None:
        """Đồng bộ trạng thái `FAILED` / `SYSTEM_CRASH` cho `InteractionTurn` và `InvestigationRun`."""
        async with session_scope() as session:
            turn_repo = InteractionTurnRepository(session)
            turn = await turn_repo.get(turn_id)
            if turn is not None:
                await turn_repo.update(turn, status=TurnStatus.FAILED)

            target_run_id = run_id or (turn.investigation_run_id if turn is not None else None)
            if target_run_id is not None:
                run_repo = InvestigationRunRepository(session)
                run = await run_repo.get(target_run_id)
                if run is not None:
                    update_fields: dict[str, Any] = {
                        "status": RunStatus.FAILED,
                        "termination_reason": TerminationReason.SYSTEM_CRASH,
                        "completed_at": datetime.now(UTC),
                    }
                    if steps is not None:
                        update_fields["iteration_steps"] = steps
                    await run_repo.update(run, **update_fields)

    async def execute_step0_for_turn(
        self,
        *,
        turn_id: uuid.UUID,
        workspace_id: uuid.UUID,
        query: str,
        base_messages: list[dict[str, Any]],
        trace: Any = None,
        thread_id: uuid.UUID | None = None,
        user_id: uuid.UUID | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Điều phối Bước 0 của `InvestigationRun` cho một `InteractionTurn` đã phân loại `INVESTIGATE`."""
        s = get_settings()
        run_id = await self.start_run_for_turn(turn_id)
        yield {
            "type": "run_started",
            "run_id": str(run_id),
            "message": "Đã khởi tạo phiên điều tra. Đang chuẩn bị ngữ cảnh...",
        }

        if trace is None:
            trace = get_telemetry().trace(
                "interaction_turn",
                id=str(turn_id),
                user_id=str(user_id) if user_id else None,
                session_id=str(thread_id) if thread_id else None,
                input=query,
                metadata={"run_id": str(run_id), "workspace_id": str(workspace_id)},
            )

        span = trace.span(
            name="agent_loop",
            input={"query": query, "messages_count": len(base_messages)},
            metadata={"run_id": str(run_id), "workspace_id": str(workspace_id)},
        )

        workspace_header = await self.load_workspace_context_header(workspace_id)
        state = AgentState.new(
            run_id,
            workspace_id,
            query,
            max_steps=s.agent_max_steps,
            timeout_s=s.agent_timeout_seconds,
            max_tool_calls=s.agent_max_tool_calls,
            base_messages=base_messages,
            trace_id=str(trace.id) if getattr(trace, "id", None) else None,
            parent_observation_id=str(span.id) if getattr(span, "id", None) else None,
        )
        _inject_workspace_header_into_messages(state.messages, workspace_header, query)
        tools = _init_default_tools(workspace_id, run_id=run_id)

        try:
            async for ev in AgentLoop(self.llm, tools=tools).run(state):
                yield ev

            termination = state.termination or TerminationReason.ANSWERED_FROM_CONTEXT
            updated_turn = await self.complete_run_and_turn(
                run_id=run_id,
                turn_id=turn_id,
                final_answer=state.final_answer,
                termination=termination,
                steps=state.step,
                evidences=state.parsed_evidences,
            )
            span.end(
                output=state.final_answer,
                metadata={
                    "termination_reason": termination.value,
                    "steps": state.step,
                    "ttft_ms": state.ttft_ms,
                    "tool_calls_count": state.tool_calls_count,
                    "evidences_count": len(state.parsed_evidences),
                    "working_memory_chunks": len(state.working_memory),
                    "external_records_count": len(state.external_records),
                    "calculations_count": len(state.calculations),
                },
            )
            trace.update(
                output=state.final_answer,
                metadata={
                    "intent": "INVESTIGATE",
                    "run_id": str(run_id),
                    "workspace_id": str(workspace_id),
                    "turn_id": str(turn_id),
                    "termination_reason": termination.value,
                    "steps": state.step,
                    "ttft_ms": state.ttft_ms,
                    "tool_calls_count": state.tool_calls_count,
                    "evidences_count": len(state.parsed_evidences),
                    "working_memory_chunks": len(state.working_memory),
                    "external_records_count": len(state.external_records),
                    "calculations_count": len(state.calculations),
                },
            )
            yield {
                "type": "final",
                "turn": TurnOut.model_validate(updated_turn).model_dump(mode="json"),
                "run_id": str(run_id),
                "termination": termination.value,
            }
        except (asyncio.CancelledError, GeneratorExit):
            with anyio.CancelScope(shield=True):
                await self.cancel_run_and_turn(
                    run_id=run_id,
                    turn_id=turn_id,
                    partial_answer=state.final_answer,
                    steps=state.step,
                )
            span.end(level="WARNING", status_message="USER_ABORTED")
            trace.update(
                output=state.final_answer or "CANCELED",
                metadata={
                    "intent": "INVESTIGATE",
                    "status": "CANCELED",
                    "run_id": str(run_id),
                    "workspace_id": str(workspace_id),
                    "turn_id": str(turn_id),
                    "termination_reason": TerminationReason.USER_ABORTED.value,
                },
            )
            raise
        except Exception:
            with anyio.CancelScope(shield=True):
                await self.fail_run_and_turn(
                    run_id=run_id,
                    turn_id=turn_id,
                    steps=state.step,
                )
            span.end(level="ERROR")
            trace.update(
                output="FAILED",
                metadata={
                    "intent": "INVESTIGATE",
                    "status": "FAILED",
                    "run_id": str(run_id),
                    "workspace_id": str(workspace_id),
                    "turn_id": str(turn_id),
                    "termination_reason": TerminationReason.SYSTEM_CRASH.value,
                },
            )
            yield {"type": "error", "message": "Lỗi hệ thống trong quá trình điều tra"}

    async def finish_run(
        self, run_id: uuid.UUID, status: RunStatus, termination: TerminationReason | None, steps: int
    ) -> None:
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
        """Phát sự kiện cho SSE (giữ tương thích ngược với `/ask` stub)."""
        s = get_settings()
        run_id = await self.start_run()
        trace = get_telemetry().trace(
            "investigation",
            user_id=str(user_id),
            session_id=str(thread_id),
            input=query,
            metadata={"run_id": str(run_id), "workspace_id": str(workspace_id)},
        )
        workspace_header = await self.load_workspace_context_header(workspace_id)
        state = AgentState.new(
            run_id,
            workspace_id,
            query,
            max_steps=s.agent_max_steps,
            timeout_s=s.agent_timeout_seconds,
            max_tool_calls=s.agent_max_tool_calls,
        )
        _inject_workspace_header_into_messages(state.messages, workspace_header, query)
        tools = _init_default_tools(workspace_id, run_id=run_id)
        yield {"type": "run_started", "run_id": str(run_id)}
        status = RunStatus.COMPLETED
        try:
            async for ev in AgentLoop(self.llm, tools=tools).run(state):
                yield ev
            yield {
                "type": "final",
                "answer": state.final_answer,
                "run_id": str(run_id),
                "termination": state.termination.value if state.termination else None,
            }
        except Exception:
            status = RunStatus.FAILED
            state.termination = TerminationReason.SYSTEM_CRASH
            yield {"type": "error", "message": "Lỗi hệ thống trong quá trình điều tra"}
            raise
        finally:
            await self.finish_run(run_id, status, state.termination, state.step)
            trace.update(output=state.termination.value if state.termination else None)

