from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import aclosing
from datetime import UTC, datetime
from typing import Any, Literal

import anyio
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import RatingEnum, RunStatus, TerminationReason, TurnStatus
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.infrastructure.database import session_scope
from app.infrastructure.llm_gateway import CallTiming, LLMGateway, get_llm_gateway
from app.infrastructure.observability import get_telemetry
from app.modules.audit.repositories.turn_metrics_repository import record_turn_metrics
from app.modules.audit.services.turn_metrics import compute_turn_metrics
from app.modules.conversation.dtos.conversation import (
    BookmarkCreate,
    BookmarkOut,
    FeedbackCreate,
    FeedbackOut,
    ThreadCreate,
    ThreadDetailOut,
    ThreadOut,
    ThreadUpdate,
    TurnCreate,
    TurnOut,
    WorkspaceBookmarkOut,
)
from app.modules.conversation.models import ConversationThread, InteractionTurn
from app.modules.conversation.repositories.conversation_repository import (
    BookmarkRepository,
    ConversationThreadRepository,
    FeedbackRepository,
    InteractionTurnRepository,
)
from app.modules.conversation.services.intent_gate_service import (
    OUT_OF_SCOPE_DETERMINISTIC_MESSAGE,
    IntentGateService,
)
from app.modules.conversation.services.resume_policy import (
    EXPIRED,
    NOT_OWNER,
    STILL_RUNNING,
    resume_block_reason,
)
from app.modules.investigation.agent.checkpoint import load_checkpoint
from app.modules.investigation.agent.prompts import (
    SYSTEM_PROMPT,
    build_shared_prefix_messages,
)
from app.modules.investigation.agent.run_lock import acquire_run_lock
from app.modules.investigation.agent.state import AgentBudget, FieldSpec
from app.modules.investigation.repositories.investigation_repository import (
    InvestigationRunRepository,
)
from app.modules.investigation.services.investigation_service import (
    InvestigationService,
    OnRunFinished,
)

logger = logging.getLogger(__name__)

CANCELED_TURN_MESSAGE = "*(Đã dừng phản hồi theo yêu cầu của chuyên viên)*"


def generate_mock_turn_answer(query: str) -> str:
    return (
        f"🤖 [Phản hồi mô phỏng] Hệ thống đã ghi nhận câu hỏi thẩm định của bạn:\n"
        f"> \"{query}\"\n\n"
        f"Hiện tại module xử lý chi tiết (RAG & Credit Investigation Agent) đang được tách biệt. "
        f"Lượt trao đổi này đã được ghi nhận thành công vào cơ sở dữ liệu."
    )


class ConversationService:
    def __init__(
        self,
        session: AsyncSession | None = None,
        *,
        llm: LLMGateway | None = None,
        intent_gate: IntentGateService | None = None,
        investigation_service: InvestigationService | None = None,
    ):
        self.session = session
        if session is not None:
            self.threads = ConversationThreadRepository(session)
            self.turns = InteractionTurnRepository(session)
            self.bookmarks = BookmarkRepository(session)
            self.feedbacks = FeedbackRepository(session)
        self._llm = llm
        self._intent_gate = intent_gate
        self._investigation_service = investigation_service

    @property
    def llm(self) -> LLMGateway:
        if self._llm is None:
            self._llm = get_llm_gateway()
        return self._llm

    @property
    def intent_gate(self) -> IntentGateService:
        if self._intent_gate is None:
            self._intent_gate = IntentGateService(llm=self.llm)
        return self._intent_gate

    @property
    def investigation_service(self) -> InvestigationService:
        if self._investigation_service is None:
            self._investigation_service = InvestigationService(llm=self.llm)
        return self._investigation_service

    async def list_threads(
        self, workspace_id: uuid.UUID, *, offset: int = 0, limit: int = 50
    ) -> list[ConversationThread]:
        return await self.threads.list_by_workspace(workspace_id, offset=offset, limit=limit)

    async def count_threads(self, workspace_id: uuid.UUID) -> int:
        return await self.threads.count_by_workspace(workspace_id)

    async def create_thread(
        self, workspace_id: uuid.UUID, user_id: uuid.UUID, data: ThreadCreate
    ) -> ThreadDetailOut:
        raw_title = (data.title or "").strip()
        initial_query = (data.initial_query or "").strip()

        if raw_title:
            title = raw_title[:500]
        elif initial_query:
            title = initial_query[:80]
        else:
            title = "Cuộc trò chuyện mới"

        thread = await self.threads.create(workspace_id=workspace_id, title=title)
        turns_out: list[TurnOut] = []

        if initial_query:
            turn = await self.turns.create(
                thread_id=thread.thread_id,
                user_id=user_id,
                user_query=initial_query,
                final_answer=generate_mock_turn_answer(initial_query),
                status=TurnStatus.COMPLETED,
            )
            turns_out.append(TurnOut.model_validate(turn))

        return ThreadDetailOut(
            thread_id=thread.thread_id,
            workspace_id=thread.workspace_id,
            title=thread.title,
            created_at=thread.created_at,
            updated_at=thread.updated_at,
            turns=turns_out,
        )

    async def update_thread(
        self,
        workspace_id: uuid.UUID,
        thread_id: uuid.UUID,
        data: ThreadUpdate,
    ) -> ThreadOut:
        thread = await self.threads.get_by_id_and_workspace(thread_id, workspace_id)
        if thread is None:
            raise NotFoundError(
                "Luồng hội thoại không tồn tại",
                details={"thread_id": str(thread_id), "workspace_id": str(workspace_id)},
            )
        cleaned_title = data.title.strip()
        if not cleaned_title:
            raise BadRequestError("Tiêu đề cuộc trò chuyện không được để trống.")
        updated_thread = await self.threads.update(
            thread,
            title=cleaned_title[:500],
            updated_at=datetime.now(UTC),
        )
        return ThreadOut.model_validate(updated_thread)

    async def _get_verified_turn(
        self,
        workspace_id: uuid.UUID,
        thread_id: uuid.UUID,
        turn_id: uuid.UUID,
        *,
        require_completed: bool = False,
    ) -> tuple[ConversationThread, InteractionTurn]:
        thread = await self.threads.get_by_id_and_workspace(thread_id, workspace_id)
        if thread is None:
            raise NotFoundError(
                "Luồng hội thoại không tồn tại",
                details={"thread_id": str(thread_id), "workspace_id": str(workspace_id)},
            )
        turn = await self.turns.get_by_id_and_thread(turn_id, thread_id)
        if turn is None:
            raise NotFoundError(
                "Lượt hỏi đáp không tồn tại",
                details={"turn_id": str(turn_id), "thread_id": str(thread_id)},
            )
        if require_completed and turn.status not in (
            TurnStatus.COMPLETED,
            TurnStatus.OUT_OF_SCOPE,
        ):
            raise BadRequestError(
                "Chỉ có thể đánh dấu hoặc đánh giá các lượt hỏi đáp đã hoàn thành."
            )
        return thread, turn

    async def get_thread_detail(
        self,
        workspace_id: uuid.UUID,
        thread_id: uuid.UUID,
        *,
        user_id: uuid.UUID | None = None,
    ) -> ThreadDetailOut:
        thread = await self.threads.get_by_id_and_workspace(thread_id, workspace_id)
        if thread is None:
            raise NotFoundError(
                "Luồng hội thoại không tồn tại",
                details={"thread_id": str(thread_id), "workspace_id": str(workspace_id)},
            )
        turns = await self.turns.list_by_thread(thread_id)
        turn_ids = [t.turn_id for t in turns]
        run_ids = [
            t.investigation_run_id
            for t in turns
            if t.investigation_run_id is not None
        ]
        bm_map: dict[uuid.UUID, Any] = {}
        fb_map: dict[uuid.UUID, Any] = {}
        enriched_runs_map: dict[uuid.UUID, tuple[Any, list[Any]]] = {}
        if user_id is not None and turn_ids:
            bm_map = await self.bookmarks.map_by_turn_ids_for_user(user_id, turn_ids)
            fb_map = await self.feedbacks.map_by_turn_ids_for_user(user_id, turn_ids)
        if run_ids and self.session is not None:
            enriched_runs_map = await self.investigation_service.enrich_runs_for_turns(
                workspace_id,
                run_ids,
                session=self.session,
            )

        turns_out: list[TurnOut] = []
        for t in turns:
            t_out = TurnOut.model_validate(t)
            if t.investigation_run_id is not None:
                run, enriched_evidences = enriched_runs_map.get(
                    t.investigation_run_id, (None, [])
                )
                if run is not None:
                    t_out.run_status = run.status
                    t_out.termination_reason = run.termination_reason
                    t_out.iteration_steps = run.iteration_steps
                t_out.evidences = list(enriched_evidences)
            bm = bm_map.get(t.turn_id)
            if bm is not None:
                t_out.bookmark = BookmarkOut.model_validate(bm)
            fb = fb_map.get(t.turn_id)
            if fb is not None:
                t_out.feedback = FeedbackOut.model_validate(fb)
            turns_out.append(t_out)

        # Chỉ lượt cuối mới chạy tiếp được
        if turns and user_id is not None and self.session is not None:
            turns_out[-1].can_resume = (
                await resume_block_reason(self.session, turns[-1], user_id=user_id) is None
            )

        return ThreadDetailOut(
            thread_id=thread.thread_id,
            workspace_id=thread.workspace_id,
            title=thread.title,
            created_at=thread.created_at,
            updated_at=thread.updated_at,
            turns=turns_out,
        )

    async def get_turn_detail_isolated(
        self,
        workspace_id: uuid.UUID,
        thread_id: uuid.UUID,
        turn_id: uuid.UUID,
        *,
        user_id: uuid.UUID | None = None,
    ) -> TurnOut:
        """Đọc chi tiết một lượt hỏi đáp trong session ngắn hạn (không giữ kết nối DB trong suốt luồng SSE)."""
        async with session_scope() as session:
            detail = await ConversationService(
                session,
                llm=self._llm,
                intent_gate=self._intent_gate,
                investigation_service=self._investigation_service,
            ).get_thread_detail(workspace_id, thread_id, user_id=user_id)
        for turn in detail.turns:
            if turn.turn_id == turn_id:
                return turn
        raise NotFoundError(
            "Lượt hỏi đáp không tồn tại",
            details={"turn_id": str(turn_id), "thread_id": str(thread_id)},
        )

    async def create_turn(
        self,
        workspace_id: uuid.UUID,
        thread_id: uuid.UUID,
        user_id: uuid.UUID,
        data: TurnCreate,
    ) -> InteractionTurn:
        thread = await self.threads.get_by_id_and_workspace(thread_id, workspace_id)
        if thread is None:
            raise NotFoundError(
                "Luồng hội thoại không tồn tại",
                details={"thread_id": str(thread_id), "workspace_id": str(workspace_id)},
            )

        query_text = data.query.strip()
        if not query_text:
            raise BadRequestError("Nội dung câu hỏi không được để trống")

        turn = await self.turns.create(
            thread_id=thread.thread_id,
            user_id=user_id,
            user_query=query_text,
            final_answer=generate_mock_turn_answer(query_text),
            status=TurnStatus.COMPLETED,
        )
        await self.threads.touch(thread.thread_id)
        return turn

    async def cancel_turn(
        self,
        workspace_id: uuid.UUID,
        thread_id: uuid.UUID,
        turn_id: uuid.UUID,
        *,
        partial_answer: str = "",
        user_id: uuid.UUID | None = None,
    ) -> TurnOut:
        """Chuyển trạng thái `InteractionTurn` sang `CANCELED` (và `InvestigationRun` nếu đã tạo)."""
        async with session_scope() as session:
            thread_repo = ConversationThreadRepository(session)
            turn_repo = InteractionTurnRepository(session)

            thread = await thread_repo.get_by_id_and_workspace(thread_id, workspace_id)
            if thread is None:
                raise NotFoundError(
                    "Luồng hội thoại không tồn tại",
                    details={"thread_id": str(thread_id), "workspace_id": str(workspace_id)},
                )

            turn = await turn_repo.get_by_id_and_thread(turn_id, thread_id)
            if turn is None:
                raise NotFoundError(
                    "Lượt hỏi đáp không tồn tại",
                    details={"turn_id": str(turn_id), "thread_id": str(thread_id)},
                )

            if turn.status == TurnStatus.PROCESSING:
                cleaned_partial = partial_answer.strip()
                if cleaned_partial:
                    answer_text = (
                        cleaned_partial
                        if CANCELED_TURN_MESSAGE in cleaned_partial
                        else f"{cleaned_partial}\n\n{CANCELED_TURN_MESSAGE}"
                    )
                else:
                    answer_text = turn.final_answer or CANCELED_TURN_MESSAGE

                await turn_repo.update(
                    turn,
                    status=TurnStatus.CANCELED,
                    final_answer=answer_text,
                )

                if turn.investigation_run_id is not None:
                    run_repo = InvestigationRunRepository(session)
                    run = await run_repo.get(turn.investigation_run_id)
                    if run is not None and run.status == RunStatus.RUNNING:
                        await run_repo.update(
                            run,
                            status=RunStatus.CANCELED,
                            termination_reason=TerminationReason.USER_ABORTED,
                            completed_at=datetime.now(UTC),
                        )

            turn_out = TurnOut.model_validate(turn)
            if user_id is not None:
                turn_out.can_resume = (
                    await resume_block_reason(session, turn, user_id=user_id) is None
                )
            return turn_out

    async def resume_turn(
        self,
        workspace_id: uuid.UUID,
        thread_id: uuid.UUID,
        turn_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> AsyncIterator[dict[str, Any]]:
        """Chạy tiếp lượt điều tra bị dừng / lỗi / treo trên cùng `turn_id` và `run_id`.

        Mọi lỗi từ chối được ném trước sự kiện đầu tiên để API trả đúng mã HTTP.
        """
        async with session_scope() as session:
            thread = await ConversationThreadRepository(session).get_by_id_and_workspace(
                thread_id, workspace_id
            )
            turn = (
                await InteractionTurnRepository(session).get_by_id_and_thread(turn_id, thread_id)
                if thread is not None
                else None
            )
            if turn is None:
                raise NotFoundError(
                    "Lượt hỏi đáp không tồn tại",
                    details={"turn_id": str(turn_id), "thread_id": str(thread_id)},
                )
            if turn.user_id != user_id:
                raise ForbiddenError(NOT_OWNER)
            run_id = turn.investigation_run_id
            # Từ chối sớm, trước khi giữ khoá của một run không chạy tiếp được
            reason = await resume_block_reason(session, turn, user_id=user_id)
            if reason is not None:
                raise ConflictError(reason)

        lock = await acquire_run_lock(run_id)
        if lock is None:
            raise ConflictError(STILL_RUNNING)

        try:
            # Đọc lại khi đã giữ khoá: lượt có thể vừa được người khác chạy xong
            async with session_scope() as session:
                turn_repo = InteractionTurnRepository(session)
                turn = await turn_repo.get_or_raise(turn_id)
                reason = await resume_block_reason(
                    session, turn, user_id=user_id, check_lock=False
                )
                if reason is not None:
                    raise ConflictError(reason)
                checkpoint = await load_checkpoint(run_id)
                if checkpoint is None or checkpoint.turn_id != turn_id:
                    raise ConflictError(EXPIRED)
                if not await turn_repo.claim_for_resume(turn_id, turn.status):
                    raise ConflictError(STILL_RUNNING)

                run_repo = InvestigationRunRepository(session)
                run = await run_repo.get_or_raise(run_id)
                await run_repo.update(
                    run, status=RunStatus.RUNNING, completed_at=None, termination_reason=None
                )
                await ConversationThreadRepository(session).touch(thread_id)
                created_at_iso = turn.created_at.isoformat()

            try:
                yield {
                    "type": "turn_started",
                    "turn_id": str(turn_id),
                    "thread_id": str(thread_id),
                    "user_query": checkpoint.user_query,
                    "created_at": created_at_iso,
                    "resumed": True,
                }
                async with aclosing(self.investigation_service.resume_run_for_turn(
                    checkpoint, lock=lock, thread_id=thread_id, user_id=user_id
                )) as events:
                    async for ev in events:
                        yield ev
            except (asyncio.CancelledError, GeneratorExit):
                with anyio.CancelScope(shield=True):
                    await self.cancel_turn(workspace_id, thread_id, turn_id)
                raise
            except Exception:
                logger.warning("turn_resume_failed", extra={"turn_id": str(turn_id)}, exc_info=True)
                with anyio.CancelScope(shield=True):
                    await self.investigation_service.fail_run_and_turn(
                        run_id=run_id, turn_id=turn_id
                    )
                yield {"type": "error", "message": "Lỗi hệ thống trong quá trình điều tra"}
        finally:
            with anyio.CancelScope(shield=True):
                await lock.release()

    async def stream_turn(
        self,
        workspace_id: uuid.UUID,
        thread_id: uuid.UUID,
        user_id: uuid.UUID,
        query: str,
        *,
        force_intent: Literal["INVESTIGATE"] | None = None,
        use_history: bool = True,
        trace_metadata: dict[str, Any] | None = None,
        on_turn_created: Callable[[AsyncSession, uuid.UUID], Awaitable[None]] | None = None,
        output_fields: list[FieldSpec] | None = None,
        agent_budget: AgentBudget | None = None,
        on_run_finished: OnRunFinished | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Điều phối vòng đời `InteractionTurn` qua SSE:
        Chặng 1: Tạo `InteractionTurn(PROCESSING)` & Langfuse Trace (`trace_id = str(turn_id)`).
        Chặng 2: Phân loại Intent (`IntentGateService` - Call 1).
        Chặng 3A (`OUT_OF_SCOPE`): Phản hồi Deterministic (không gọi thêm LLM, không tạo Run).
        Chặng 3B (`CHITCHAT`): Gọi LLM Call 2 trực tiếp trên `InteractionTurn` (không tạo Run).
        Chặng 3C (`INVESTIGATE`): Ủy quyền sang `InvestigationService.execute_step0_for_turn`.
        Chặng 4: Bắt `asyncio.CancelledError` để đồng bộ trạng thái `CANCELED`.

        Tham số tùy chọn (mặc định giữ nguyên hành vi chat thường; dùng cho lượt sinh trang thẩm định):
        - `force_intent="INVESTIGATE"`: bỏ qua Chặng 2, luôn đi nhánh INVESTIGATE.
        - `use_history=False`: không nạp lịch sử hội thoại vào prompt.
        - `trace_metadata`: metadata bổ sung cho Langfuse trace (ví dụ `origin`, `section_id`).
        - `on_turn_created(session, turn_id)`: chạy trong cùng transaction với lúc tạo turn.
        - `output_fields`, `agent_budget`, `on_run_finished`: chỉ có tác dụng ở nhánh INVESTIGATE, chuyển
          thẳng xuống `InvestigationService.execute_step0_for_turn` (sinh section thẩm định).
        """
        query_text = (query or "").strip()
        if not query_text:
            raise BadRequestError("Nội dung câu hỏi không được để trống")

        t_turn_start = time.perf_counter()  # gốc thời gian của số đo hiệu năng (trang Hiệu năng AI)
        metrics_origin = (
            "APPRAISAL" if str((trace_metadata or {}).get("origin", "")).lower() == "appraisal" else "CHAT"
        )
        s = get_settings()

        # ---- Chặng 1: Khởi tạo Turn & Lịch sử hội thoại --------------------
        async with session_scope() as session:
            thread_repo = ConversationThreadRepository(session)
            turn_repo = InteractionTurnRepository(session)

            thread = await thread_repo.get_by_id_and_workspace(thread_id, workspace_id)
            if thread is None:
                raise NotFoundError(
                    "Luồng hội thoại không tồn tại",
                    details={"thread_id": str(thread_id), "workspace_id": str(workspace_id)},
                )

            history_turns = (
                await turn_repo.list_recent_completed_by_thread(
                    thread_id, limit=s.intent_history_max_turns
                )
                if use_history
                else []
            )
            turn = await turn_repo.create(
                thread_id=thread_id,
                user_id=user_id,
                user_query=query_text,
                status=TurnStatus.PROCESSING,
            )
            await thread_repo.touch(thread_id)
            turn_id = turn.turn_id
            if on_turn_created is not None:
                await on_turn_created(session, turn_id)
            turn_created_at_iso = turn.created_at.isoformat()

        trace = get_telemetry().trace(
            "interaction_turn",
            id=str(turn_id),
            user_id=str(user_id),
            session_id=str(thread_id),
            input=query_text,
            metadata={
                "workspace_id": str(workspace_id),
                "turn_id": str(turn_id),
                **(trace_metadata or {}),
            },
        )

        collected_chitchat: list[str] = []
        chitchat_timings: list[CallTiming] = []
        delegated_to_agent = False  # nhánh INVESTIGATE tự ghi số đo trong InvestigationService

        try:
            yield {
                "type": "turn_started",
                "turn_id": str(turn_id),
                "thread_id": str(thread_id),
                "user_query": query_text,
                "created_at": turn_created_at_iso,
            }

            # ---- Chặng 2: Phân loại Intent (Call 1 - Gatekeeper) ------------
            base_messages = build_shared_prefix_messages(
                SYSTEM_PROMPT, history_turns, query_text
            )
            if force_intent is not None:
                intent = force_intent
                yield {"type": "intent_decided", "intent": intent, "confidence": 1.0}
            else:
                yield {
                    "type": "status",
                    "phase": "intent_routing",
                    "message": "Đang phân tích ý định câu hỏi và điều hướng...",
                }
                decision = await self.intent_gate.classify(
                    base_messages=base_messages,
                    tools=None,
                    trace=trace,
                )
                intent = decision.intent
                yield {
                    "type": "intent_decided",
                    "intent": decision.intent,
                    "confidence": round(decision.confidence, 4),
                }

            # ---- Chặng 3A: Nhánh OUT_OF_SCOPE (Deterministic, Run = NULL) ---
            if intent == "OUT_OF_SCOPE":
                reply_text = OUT_OF_SCOPE_DETERMINISTIC_MESSAGE
                yield {"type": "token", "delta": reply_text}

                async with session_scope() as session:
                    turn_repo = InteractionTurnRepository(session)
                    turn_obj = await turn_repo.get_or_raise(turn_id)
                    if turn_obj.status != TurnStatus.CANCELED:
                        turn_obj = await turn_repo.update(
                            turn_obj,
                            status=TurnStatus.OUT_OF_SCOPE,
                            final_answer=reply_text,
                            investigation_run_id=None,
                        )
                    turn_out_dict = TurnOut.model_validate(turn_obj).model_dump(mode="json")

                trace.update(output=reply_text, metadata={"intent": "OUT_OF_SCOPE"})
                yield {
                    "type": "final",
                    "turn": turn_out_dict,
                    "run_id": None,
                    "termination": None,
                }
                return

            # ---- Chặng 3B: Nhánh CHITCHAT (Call 2 trực tiếp, Run = NULL) ----
            if intent == "CHITCHAT":
                yield {
                    "type": "status",
                    "phase": "streaming_answer",
                    "message": "Đang phản hồi trao đổi...",
                }
                span = trace.span(
                    name="chitchat_response",
                    input={"messages_count": len(base_messages)},
                )
                chitchat_kwargs: dict[str, Any] = {
                    "enable_thinking": False,
                    "extra_body": {"reasoning": {"enabled": False}},
                }
                if getattr(trace, "id", None):
                    chitchat_kwargs["trace_id"] = str(trace.id)
                    chitchat_kwargs["name"] = "chitchat_call_2"
                    if getattr(span, "id", None):
                        chitchat_kwargs["parent_observation_id"] = str(span.id)
                try:
                    if hasattr(self.llm, "stream"):
                        try:
                            async for chunk in self.llm.stream(
                                base_messages, timing_sink=chitchat_timings, **chitchat_kwargs
                            ):
                                if chunk.delta:
                                    collected_chitchat.append(chunk.delta)
                                    yield {"type": "token", "delta": chunk.delta}
                        except NotImplementedError:
                            res = await self.llm.chat(
                                base_messages, **chitchat_kwargs
                            )
                            if res.content:
                                collected_chitchat.append(res.content)
                                yield {"type": "token", "delta": res.content}
                    else:
                        res = await self.llm.chat(base_messages, **chitchat_kwargs)
                        if res.content:
                            collected_chitchat.append(res.content)
                            yield {"type": "token", "delta": res.content}

                    chitchat_answer = "".join(collected_chitchat).strip()
                    span.end(output=chitchat_answer)
                except (asyncio.CancelledError, GeneratorExit):
                    span.end(level="WARNING", status_message="USER_ABORTED")
                    raise
                except Exception:
                    span.end(level="ERROR")
                    raise

                async with session_scope() as session:
                    turn_repo = InteractionTurnRepository(session)
                    turn_obj = await turn_repo.get_or_raise(turn_id)
                    if turn_obj.status != TurnStatus.CANCELED:
                        turn_obj = await turn_repo.update(
                            turn_obj,
                            status=TurnStatus.COMPLETED,
                            final_answer=chitchat_answer,
                            investigation_run_id=None,
                        )
                    turn_out_dict = TurnOut.model_validate(turn_obj).model_dump(mode="json")

                trace.update(
                    output=chitchat_answer,
                    metadata={
                        "intent": "CHITCHAT",
                        "workspace_id": str(workspace_id),
                        "turn_id": str(turn_id),
                    },
                )
                yield {
                    "type": "final",
                    "turn": turn_out_dict,
                    "run_id": None,
                    "termination": None,
                }
                return

            # ---- Chặng 3C: Nhánh INVESTIGATE (Ủy quyền InvestigationService) -
            delegated_to_agent = True
            async with aclosing(self.investigation_service.execute_step0_for_turn(
                turn_id=turn_id,
                workspace_id=workspace_id,
                thread_id=thread_id,
                user_id=user_id,
                query=query_text,
                base_messages=base_messages,
                trace=trace,
                output_fields=output_fields,
                agent_budget=agent_budget,
                on_run_finished=on_run_finished,
                turn_started_at=t_turn_start,
                metrics_origin=metrics_origin,
            )) as events:
                async for ev in events:
                    yield ev

        except (asyncio.CancelledError, GeneratorExit):
            with anyio.CancelScope(shield=True):
                await self.cancel_turn(
                    workspace_id,
                    thread_id,
                    turn_id,
                    partial_answer="".join(collected_chitchat).strip(),
                )
            trace.update(output="CANCELED", metadata={"status": "CANCELED"})
            raise
        except Exception:
            with anyio.CancelScope(shield=True):
                async with session_scope() as session:
                    turn_repo = InteractionTurnRepository(session)
                    turn_obj = await turn_repo.get(turn_id)
                    if turn_obj is not None and turn_obj.status == TurnStatus.PROCESSING:
                        await turn_repo.update(turn_obj, status=TurnStatus.FAILED)
            trace.update(metadata={"status": "FAILED"})
            yield {"type": "error", "message": "Lỗi hệ thống trong quá trình xử lý câu hỏi"}
        finally:
            if not delegated_to_agent:
                with anyio.CancelScope(shield=True):
                    await self._record_non_agent_metrics(
                        turn_id=turn_id,
                        t0=t_turn_start,
                        timings=chitchat_timings,
                        origin=metrics_origin,
                    )

    @staticmethod
    async def _record_non_agent_metrics(
        *, turn_id: uuid.UUID, t0: float, timings: list[CallTiming], origin: str
    ) -> None:
        """Số đo của lượt không chạy agent (chitchat, ngoài phạm vi, lỗi sớm). Best-effort."""
        try:
            values = compute_turn_metrics(t0=t0, t_end=time.perf_counter(), timings=timings)
            await record_turn_metrics(
                turn_id=turn_id,
                run_id=None,
                model_name=get_settings().llm_model if timings else None,
                values=values,
                origin=origin,
            )
        except Exception:
            logger.warning("turn_metrics_compute_failed", extra={"turn_id": str(turn_id)}, exc_info=True)

    async def list_workspace_bookmarks(
        self, workspace_id: uuid.UUID, user_id: uuid.UUID, *, offset: int = 0, limit: int = 50
    ) -> list[WorkspaceBookmarkOut]:
        rows = await self.bookmarks.list_by_workspace_and_user(
            workspace_id, user_id, offset=offset, limit=limit
        )
        return [
            WorkspaceBookmarkOut(
                bookmark_id=bm.bookmark_id,
                turn_id=turn.turn_id,
                thread_id=thread.thread_id,
                thread_title=thread.title,
                user_query=turn.user_query,
                final_answer=turn.final_answer,
                note=bm.note,
                created_at=bm.created_at,
            )
            for bm, turn, thread in rows
        ]

    async def count_workspace_bookmarks(
        self, workspace_id: uuid.UUID, user_id: uuid.UUID
    ) -> int:
        return await self.bookmarks.count_by_workspace_and_user(workspace_id, user_id)

    async def upsert_bookmark(
        self,
        workspace_id: uuid.UUID,
        thread_id: uuid.UUID,
        turn_id: uuid.UUID,
        user_id: uuid.UUID,
        data: BookmarkCreate,
    ) -> BookmarkOut:
        await self._get_verified_turn(
            workspace_id, thread_id, turn_id, require_completed=True
        )
        cleaned_note = data.note.strip() if data.note and data.note.strip() else None
        bm = await self.bookmarks.upsert_for_user_and_turn(user_id, turn_id, cleaned_note)
        return BookmarkOut.model_validate(bm)

    async def delete_bookmark(
        self,
        workspace_id: uuid.UUID,
        thread_id: uuid.UUID,
        turn_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> None:
        await self._get_verified_turn(workspace_id, thread_id, turn_id)
        bm = await self.bookmarks.get_for(user_id, turn_id)
        if bm is not None:
            await self.bookmarks.delete(bm)

    async def upsert_feedback(
        self,
        workspace_id: uuid.UUID,
        thread_id: uuid.UUID,
        turn_id: uuid.UUID,
        user_id: uuid.UUID,
        data: FeedbackCreate,
    ) -> FeedbackOut:
        await self._get_verified_turn(
            workspace_id, thread_id, turn_id, require_completed=True
        )
        if data.rating == RatingEnum.BAD and len(data.reasons) == 0:
            raise BadRequestError(
                "Khi đánh giá chưa tốt (BAD), vui lòng chọn ít nhất một mã nguyên nhân lỗi."
            )
        normalized_reasons = list(dict.fromkeys(data.reasons))
        cleaned_comment = (
            data.comment.strip() if data.comment and data.comment.strip() else None
        )
        fb = await self.feedbacks.upsert_for_user_and_turn(
            user_id,
            turn_id,
            rating=data.rating,
            reasons=normalized_reasons,
            comment=cleaned_comment,
        )

        score_val = 1.0 if data.rating == RatingEnum.GOOD else 0.0
        reason_tags = ", ".join(r.value for r in normalized_reasons)
        if reason_tags and cleaned_comment:
            score_comment: str | None = f"[{reason_tags}] {cleaned_comment}"
        elif reason_tags:
            score_comment = f"[{reason_tags}]"
        else:
            score_comment = cleaned_comment

        get_telemetry().score(
            trace_id=str(turn_id),
            name="analyst_feedback",
            value=score_val,
            comment=score_comment,
        )
        return FeedbackOut.model_validate(fb)

    async def delete_feedback(
        self,
        workspace_id: uuid.UUID,
        thread_id: uuid.UUID,
        turn_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> None:
        await self._get_verified_turn(workspace_id, thread_id, turn_id)
        fb = await self.feedbacks.get_for(user_id, turn_id)
        if fb is not None:
            await self.feedbacks.delete(fb)

