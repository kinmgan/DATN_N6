"""Vòng lặp điều phối ReAct (`AgentLoop`) cho Phase 1 — Single-Agent Harness.

Hợp đồng với `InvestigationService`:
- `AgentLoop.run(state)` là async generator phát các sự kiện dict (`{"type": "step"|"token", ...}`).
- Hỗ trợ hai chế độ hoạt động:
  1. **Chế độ ReAct đa bước (khi `tools` được cung cấp):**
     - Lặp `while True` kiểm tra ngân sách (`max_steps`, `max_tool_calls`, `timeout`).
     - Gọi `self.llm.chat(messages, tools=tool_specs)` ở từng bước suy luận.
     - Nếu LLM yêu cầu gọi tool (`res.tool_calls` khác rỗng): phát SSE `phase="tool_execution"`,
       mở child span trên Langfuse, thực thi từng tool an toàn (`try/except`), nạp bằng chứng vào
       `state.working_memory` & `state.calculations`, và đẩy `role="tool"` vào `state.messages`.
     - Nếu LLM không gọi thêm tool: phân tích đầu ra qua `parse_agent_final_output()` kèm Guardrail
       chống bịa đặt `chunk_id`, hỗ trợ 1 nhịp `JSON_REPAIR_PROMPT` khi lệch JSON (nếu đã gọi tool
       và còn ngân sách), phát `token` sạch và chốt `TerminationReason`.
     - Nếu chạm trần ngân sách sau khi đã thực hiện ít nhất 1 bước (`state.step > 0` hoặc
       `state.tool_calls_count > 0`): chuyển sang nhánh **Graceful Stop (Force Final Synthesis)**
       gọi `self.llm.chat(..., tools=None)` kèm `FORCE_FINAL_SYNTHESIS_PROMPT`.
  2. **Chế độ Bước 0 tương thích ngược (khi `tools` rỗng / `None`):**
     - Duy trì hành vi streaming Bước 0 của Tuần 7 để đảm bảo tương thích 100% với các luồng
       và bài kiểm thử chưa truyền công cụ.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from app.core.config import get_settings
from app.core.enums import TerminationReason
from app.infrastructure.llm_gateway import ChatResult, LLMGateway
from app.infrastructure.observability import get_telemetry
from app.modules.investigation.agent.context_budget import (
    MIN_TOOL_ROUND_TOKENS,
    build_llm_view,
    estimate_context_tokens,
    estimate_tokens,
    fit_search_view,
)
from app.modules.investigation.agent.parser import (
    ParsedAgentOutput,
    parse_agent_final_output,
)
from app.modules.investigation.agent.prompts import (
    FORCE_FINAL_SYNTHESIS_PROMPT,
    JSON_REPAIR_PROMPT,
    SYSTEM_PROMPT,
    build_field_output_instruction,
    build_shared_prefix_messages,
)
from app.modules.investigation.agent.safety import wrap_untrusted_tool_content
from app.modules.investigation.agent.state import (
    AgentState,
    CalculationMemoryItem,
    ChunkMemoryItem,
    ExternalRecordMemoryItem,
)
from app.modules.investigation.agent.verifier import verify_final_answer
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.investigation.tools.query_cic import CIC_NEEDS_CONFIRMATION

logger = logging.getLogger(__name__)

_TOOL_DISPLAY_MESSAGES: dict[str, str] = {
    "list_documents": "Đang tra cứu danh mục tài liệu...",
    "search_documents": "Đang tìm kiếm thông tin trong hồ sơ doanh nghiệp...",
    "search_knowledge": "Đang tra cứu quy định và kho tri thức nội bộ...",
    "query_cic": "Đang truy vấn báo cáo tín dụng trên hệ thống CIC...",
    "query_t24": "Đang tra cứu số dư và dòng tiền trên Core Banking T24...",
    "calculate": "Đang thực hiện phép tính tài chính...",
}


def _build_thinking_step_message(step: int) -> str:
    """Tạo thông điệp hiển thị trên UI cho từng bước suy luận của Agent."""
    if step == 0:
        return "Bước 0: Đang suy luận và phân tích yêu cầu với mô hình AI..."
    return f"Bước {step}: Đang đối chiếu dữ liệu và suy luận bước tiếp theo..."


def _build_tool_execution_message(tool_name: str, arguments: dict[str, Any] | None = None) -> str:
    """Tạo thông điệp tiếng Việt thân thiện khi Agent đang thực thi công cụ."""
    base_msg = _TOOL_DISPLAY_MESSAGES.get(tool_name)
    if base_msg is not None:
        return base_msg
    return f"Đang thực thi công cụ {tool_name}..."


def _to_uuid(value: Any) -> uuid.UUID | None:
    """Chuyển đổi giá trị bất kỳ sang `uuid.UUID` một cách an toàn."""
    if isinstance(value, uuid.UUID):
        return value
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    try:
        return uuid.UUID(raw)
    except ValueError:
        return None


def _ingest_tool_sources(state: AgentState, sources: list[dict[str, Any]]) -> None:
    """Nạp các bằng chứng văn bản (`ChunkMemoryItem`), kết quả tính toán (`CalculationMemoryItem`),
    và bản ghi truy vấn hệ thống ngoài (`ExternalRecordMemoryItem`) từ `ToolResult.sources`
    vào `state.working_memory`, `state.calculations`, và `state.external_records`.
    """
    for src in sources:
        if not isinstance(src, dict):
            continue

        # 1. Bằng chứng văn bản từ `search_documents` / `search_knowledge`
        raw_chunk_id = src.get("chunk_id") or src.get("document_chunk_id")
        chunk_uuid = _to_uuid(raw_chunk_id)
        if chunk_uuid is not None:
            content_uuid = _to_uuid(src.get("content_id")) or chunk_uuid
            doc_uuid = _to_uuid(src.get("doc_id")) or chunk_uuid
            doc_title = str(src.get("doc_title") or "Tài liệu hồ sơ").strip()
            doc_type = (
                str(src["document_type"]).strip()
                if src.get("document_type") is not None
                else None
            )
            source_scope = str(src.get("source_scope") or "workspace").strip()

            raw_page = src.get("page_number")
            page_number: int | None = None
            if raw_page is not None:
                try:
                    page_number = int(raw_page)
                except (TypeError, ValueError):
                    page_number = None

            quote = str(src.get("quote") or src.get("chunk_text") or "")

            raw_dist = src.get("distance")
            distance: float | None = None
            if raw_dist is not None:
                try:
                    distance = float(raw_dist)
                except (TypeError, ValueError):
                    distance = None

            state.working_memory[str(chunk_uuid)] = ChunkMemoryItem(
                chunk_id=chunk_uuid,
                content_id=content_uuid,
                doc_id=doc_uuid,
                doc_title=doc_title,
                document_type=doc_type,
                source_scope=source_scope,
                page_number=page_number,
                quote=quote,
                distance=distance,
            )

        # 2. Bằng chứng tính toán từ `calculate`
        calc_data: dict[str, Any] | None = None
        if isinstance(src.get("calculation"), dict):
            calc_data = src["calculation"]
        elif "formula_name" in src and "result" in src:
            calc_data = src

        if calc_data is not None:
            try:
                formula_name = str(calc_data.get("formula_name") or "").strip()
                expression = str(calc_data.get("expression") or "").strip()
                raw_vars = calc_data.get("variables") or {}
                variables: dict[str, float] = {}
                if isinstance(raw_vars, dict):
                    for k, v in raw_vars.items():
                        if not isinstance(v, bool) and isinstance(v, (int, float)):
                            variables[str(k)] = float(v)
                result_val = float(calc_data.get("result", 0.0))
                unit = (
                    str(calc_data["unit"]).strip()
                    if calc_data.get("unit") is not None
                    else None
                )
                period = (
                    str(calc_data["period"]).strip()
                    if calc_data.get("period") is not None
                    else None
                )
                state.calculations.append(
                    CalculationMemoryItem(
                        formula_name=formula_name,
                        expression=expression,
                        variables=variables,
                        result=result_val,
                        unit=unit,
                        period=period,
                    )
                )
            except (TypeError, ValueError):
                logger.warning("agent_loop_skip_invalid_calculation_source", exc_info=True)

        # 3. Bằng chứng truy vấn hệ thống ngoài từ `query_cic` / `query_t24`
        raw_ext_id = src.get("external_query_record_id") or src.get("record_id")
        ext_uuid = _to_uuid(raw_ext_id)
        if ext_uuid is not None and src.get("system_code"):
            state.external_records[str(ext_uuid)] = ExternalRecordMemoryItem(
                record_id=ext_uuid,
                system_code=str(src.get("system_code")).strip().upper(),
                lookup_key=str(src.get("lookup_key") or "").strip(),
                summary_quote=str(
                    src.get("summary_quote") or f"Bản ghi truy vấn {src.get('system_code')}"
                ).strip(),
                response_status=str(src.get("response_status") or "SUCCESS").strip(),
            )


def _run_verification(state: AgentState) -> dict[str, Any] | None:
    """Bước VERIFYING nhẹ (chỉ quan sát): kiểm chứng trích dẫn, ghi `state.verification` + log.

    Không chặn, không sửa `final_answer`, không bao giờ làm hỏng phiên. Trả về sự kiện SSE `verifying`
    khi có bằng chứng để kiểm chứng, ngược lại trả `None`.
    """
    if not state.final_answer or not state.parsed_evidences:
        return None
    try:
        report = verify_final_answer(
            state.final_answer,
            state.parsed_evidences,
            state.working_memory,
            state.calculations,
        )
    except Exception:  # pragma: no cover - verifier không bao giờ làm hỏng nghiệp vụ
        logger.warning("agent_verification_failed", exc_info=True)
        return None

    state.verification = report.as_dict()
    log_fn = logger.warning if report.has_issues else logger.info
    log_fn(
        "agent_verification_report",
        extra={"run_id": str(state.run_id), "verification": state.verification},
    )
    return {
        "type": "step",
        "step": state.step,
        "phase": "verifying",
        "message": "Đang kiểm chứng số liệu và trích dẫn...",
    }


def _start_tool_span(
    state: AgentState,
    tool_name: str,
    arguments: dict[str, Any],
) -> Any:
    """Mở child span trên Langfuse cho một lần thực thi tool (an toàn tuyệt đối khi Langfuse tắt)."""
    telemetry = get_telemetry()
    if not telemetry.enabled or not state.trace_id or getattr(telemetry, "_client", None) is None:
        return None
    try:
        span_kwargs: dict[str, Any] = {
            "trace_id": state.trace_id,
            "name": f"tool:{tool_name}",
            "input": arguments,
            "metadata": {
                "run_id": str(state.run_id),
                "workspace_id": str(state.workspace_id),
                "step": state.step,
                "tool_call_index": state.tool_calls_count + 1,
            },
        }
        if state.parent_observation_id:
            span_kwargs["parent_observation_id"] = state.parent_observation_id
        return telemetry._client.span(**span_kwargs)
    except Exception:  # pragma: no cover - telemetry không bao giờ làm hỏng nghiệp vụ
        logger.warning("langfuse_tool_span_start_failed", exc_info=True)
        return None


def _end_tool_span(span: Any, tool_res: ToolResult) -> None:
    """Đóng child span của tool trên Langfuse."""
    if span is None:
        return
    try:
        span.end(
            output=tool_res.content,
            level="WARNING" if tool_res.is_error else "DEFAULT",
            metadata={
                "is_error": tool_res.is_error,
                "sources_count": len(tool_res.sources),
            },
        )
    except Exception:  # pragma: no cover
        logger.warning("langfuse_tool_span_end_failed", exc_info=True)


def _context_limits(max_output_tokens: int | None = None) -> tuple[int, int] | None:
    """`(trần mềm, trần cứng)` theo token cho phần prompt; `None` khi tắt chặn context."""
    s = get_settings()
    if s.llm_context_window <= 0:
        return None
    hard = s.llm_context_window - (max_output_tokens or s.llm_max_tokens)
    return hard - s.agent_context_reserve_tokens, hard


def _record_usage(state: AgentState, res: ChatResult, sent_messages: int) -> None:
    prompt_tokens = res.usage.prompt_tokens
    state.last_prompt_tokens = prompt_tokens
    state.measured_messages = sent_messages
    state.peak_prompt_tokens = max(state.peak_prompt_tokens, prompt_tokens)


def _prepare_tool_message(
    state: AgentState,
    tool_name: str,
    tool_res: ToolResult,
    tool_specs: list[dict[str, Any]],
) -> str:
    """Nạp bằng chứng và dựng nội dung `role="tool"` (đã gọn, khử trùng, vừa trần context).

    Chỉ đoạn trích LLM thực sự nhìn thấy mới vào `working_memory`.
    """
    if tool_res.is_error:
        return wrap_untrusted_tool_content(tool_name, tool_res.content, is_error=True)

    view = build_llm_view(tool_name, tool_res.content, state.working_memory.keys())
    dropped: set[str] = set()
    limits = _context_limits(state.max_output_tokens)
    if limits is not None:
        used = estimate_context_tokens(state, tool_specs)
        view, dropped = fit_search_view(
            tool_name,
            view,
            measure=lambda v: estimate_tokens(wrap_untrusted_tool_content(tool_name, v)),
            soft_tokens=limits[0] - used,
            hard_tokens=limits[1] - used,
        )
    if dropped:
        state.context_trimmed_chunks += len(dropped)
        logger.warning(
            "agent_context_results_trimmed",
            extra={"run_id": str(state.run_id), "tool": tool_name, "dropped": len(dropped)},
        )

    sources = [
        src
        for src in tool_res.sources
        if not (isinstance(src, dict) and str(src.get("chunk_id")) in dropped)
    ]
    if sources:
        _ingest_tool_sources(state, sources)
    return wrap_untrusted_tool_content(tool_name, view)


class AgentLLMError(Exception):
    """Gọi LLM thất bại hoặc quá hạn trong vòng lặp agent (đã hết retry của SDK)."""


class AgentLoop:
    """Bộ điều phối vòng lặp ReAct cho Agent Thẩm định Tín dụng."""

    def __init__(
        self,
        llm: LLMGateway,
        tools: list[BaseTool] | None = None,
        *,
        llm_timeout_s: float | None = None,
        on_checkpoint: Callable[[AgentState], Awaitable[None]] | None = None,
    ):
        self.llm = llm
        self.on_checkpoint = on_checkpoint
        self.tools: dict[str, BaseTool] = {t.name: t for t in (tools or [])}
        self.llm_timeout_s = (
            llm_timeout_s
            if llm_timeout_s is not None
            else get_settings().agent_llm_step_timeout_seconds
        )

    async def _chat(self, messages: list[dict[str, Any]], **kwargs: Any) -> ChatResult:
        """Gọi LLM có trần thời gian. `CancelledError` (người dùng bấm Dừng) đi xuyên qua."""
        # `timeout` trong kwargs (trần riêng của lượt) cũng được SDK dùng cho từng request
        ceiling = kwargs.get("timeout", self.llm_timeout_s)
        try:
            return await asyncio.wait_for(self.llm.chat(messages, **kwargs), timeout=ceiling)
        except Exception as exc:
            raise AgentLLMError(f"Gọi LLM thất bại: {type(exc).__name__}") from exc

    async def run(self, state: AgentState) -> AsyncIterator[dict[str, Any]]:
        """Thực thi vòng lặp điều tra của Agent và phát các sự kiện SSE (`step`, `token`)."""
        # Chốt chặn giới hạn ban đầu trước khi thực hiện bất kỳ bước nào
        # Run nạp từ checkpoint (đã có bước) đi tiếp xuống vòng lặp để được tổng hợp cưỡng bức
        initial_limit = state.check_limits()
        if initial_limit is not None and state.step == 0 and state.tool_calls_count == 0:
            state.termination = initial_limit
            return

        if not state.messages:
            state.messages = build_shared_prefix_messages(
                SYSTEM_PROMPT, [], state.user_query
            )

        # Tương thích ngược với Bước 0 (Tuần 7) khi không cấu hình công cụ
        if not self.tools:
            async for ev in self._run_step0_without_tools(state):
                yield ev
            return

        tool_specs = [t.spec() for t in self.tools.values()]
        t_run_start = time.perf_counter()

        while True:
            limit_reason = state.check_limits()
            context_full = (
                limit_reason is None
                and state.tool_calls_count > 0
                and not self._context_has_room(state, tool_specs, MIN_TOOL_ROUND_TOKENS)
            )
            if context_full:
                # Không có TerminationReason riêng (enum ở DB): coi như hết ngân sách điều tra
                limit_reason = TerminationReason.MAX_STEPS_EXCEEDED
                logger.warning(
                    "agent_context_limit_reached",
                    extra={"run_id": str(state.run_id), "step": state.step},
                )
            if limit_reason is not None:
                # Chạm trần sau khi đã thực hiện ít nhất 1 bước -> Force Final Synthesis
                async for ev in self._force_final_synthesis(
                    state,
                    limit_reason=limit_reason,
                    t_run_start=t_run_start,
                ):
                    yield ev
                return

            current_step = state.step
            yield {
                "type": "step",
                "step": current_step,
                "phase": f"thinking_step_{current_step}",
                "message": _build_thinking_step_message(current_step),
            }

            llm_kwargs = self._build_llm_kwargs(
                state,
                name=f"agent_step_{current_step}",
            )
            sent_messages = len(state.messages)
            res = await self._chat(
                state.messages,
                tools=tool_specs,
                **llm_kwargs,
            )
            _record_usage(state, res, sent_messages)
            if state.ttft_ms is None:
                state.ttft_ms = round((time.perf_counter() - t_run_start) * 1000.0, 2)

            state.step += 1

            # Trường hợp A: LLM yêu cầu gọi Tool (Bước trung gian ReAct)
            if res.tool_calls:
                assistant_tool_calls = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(
                                tc.arguments if isinstance(tc.arguments, dict) else {},
                                ensure_ascii=False,
                            ),
                        },
                    }
                    for tc in res.tool_calls
                ]
                state.messages.append(
                    {
                        "role": "assistant",
                        "content": res.content or "",
                        "tool_calls": assistant_tool_calls,
                    }
                )

                for tc in res.tool_calls:
                    # Kiểm tra ngân sách gọi tool trước mỗi lần thực thi
                    if state.tool_calls_count >= state.max_tool_calls:
                        skipped_payload = {
                            "error": (
                                "Đã chạm giới hạn số lần gọi công cụ tối đa trong phiên điều tra "
                                f"({state.max_tool_calls}). Không thể thực thi thêm '{tc.name}'."
                            )
                        }
                        state.messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": tc.id,
                                "name": tc.name,
                                "content": json.dumps(skipped_payload, ensure_ascii=False),
                            }
                        )
                        continue

                    tc_args = tc.arguments if isinstance(tc.arguments, dict) else {}
                    yield {
                        "type": "step",
                        "step": state.step,
                        "phase": "tool_execution",
                        "tool": tc.name,
                        "message": _build_tool_execution_message(tc.name, tc_args),
                    }

                    tool_span = _start_tool_span(state, tc.name, tc_args)
                    t_tool = time.perf_counter()
                    try:
                        tool_res = await self._execute_single_tool(tc.name, tc_args)
                    finally:
                        state.tool_ms += (time.perf_counter() - t_tool) * 1000.0
                    state.tool_calls_count += 1

                    _end_tool_span(tool_span, tool_res)

                    if (
                        tc.name == "query_cic"
                        and isinstance(tool_res.content, dict)
                        and tool_res.content.get("status") == CIC_NEEDS_CONFIRMATION
                    ):
                        yield {
                            "type": "step",
                            "step": state.step,
                            "phase": "cic_confirmation_required",
                            "tool": tc.name,
                            "message": "Chưa có dữ liệu CIC: cần chuyên viên xác nhận trước khi tra cứu.",
                        }

                    state.messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "name": tc.name,
                            "content": _prepare_tool_message(
                                state, tc.name, tool_res, tool_specs
                            ),
                        }
                    )

                # Ranh giới bước: mọi tool_calls đã có kết quả nên trạng thái đủ để chạy tiếp
                if self.on_checkpoint is not None:
                    await self.on_checkpoint(state)
                continue

            # Trường hợp B: LLM không gọi Tool nữa -> Phản hồi kết luận cuối cùng
            parsed = parse_agent_final_output(
                res.content,
                state.working_memory,
                external_records=state.external_records,
                allowed_fields=state.allowed_fields,
            )

            # Nếu đã có gọi tool, còn ngân sách bước, nhưng LLM trả lệch JSON (hoặc thiếu/hỏng `fields`) -> nhắc chuẩn hóa 1 nhịp
            if (
                (not parsed.is_valid_json or parsed.fields_invalid)
                and state.tool_calls_count > 0
                and state.check_limits() is None
                and self._context_has_room(state, tool_specs, estimate_tokens(res.content or ""))
            ):
                parsed = await self._attempt_json_repair(
                    state,
                    raw_assistant_content=res.content,
                    initial_parsed=parsed,
                )
            else:
                state.messages.append(
                    {"role": "assistant", "content": res.content or ""}
                )

            state.final_answer = parsed.final_answer
            state.parsed_evidences = parsed.evidences
            state.parsed_fields = parsed.fields
            state.fields_invalid = parsed.fields_invalid

            verify_event = _run_verification(state)
            if verify_event is not None:
                yield verify_event

            if parsed.insufficient_evidence:
                state.termination = TerminationReason.INSUFFICIENT_EVIDENCE
            elif state.tool_calls_count == 0:
                state.termination = TerminationReason.ANSWERED_FROM_CONTEXT
            else:
                state.termination = TerminationReason.GOAL_REACHED

            if state.final_answer:
                yield {"type": "token", "delta": state.final_answer}
            return

    @staticmethod
    def _context_has_room(
        state: AgentState, tool_specs: list[dict[str, Any]], extra_tokens: int
    ) -> bool:
        limits = _context_limits(state.max_output_tokens)
        if limits is None:
            return True
        return estimate_context_tokens(state, tool_specs) + extra_tokens <= limits[0]

    async def _execute_single_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> ToolResult:
        """Thực thi một công cụ đơn lẻ với cơ chế bắt lỗi an toàn để không làm gãy cả Run."""
        tool = self.tools.get(tool_name)
        if tool is None:
            available = ", ".join(sorted(self.tools.keys()))
            return ToolResult(
                content={
                    "error": (
                        f"Công cụ '{tool_name}' không tồn tại. "
                        f"Các công cụ hợp lệ: {available}."
                    )
                },
                is_error=True,
            )

        if "_raw" in arguments and len(arguments) == 1:
            return ToolResult(
                content={
                    "error": (
                        f"Tham số JSON truyền vào công cụ '{tool_name}' bị lỗi cú pháp: "
                        f"{arguments.get('_raw')!r}."
                    )
                },
                is_error=True,
            )

        try:
            return await tool.run(**arguments)
        except (asyncio.CancelledError, GeneratorExit):
            raise
        except Exception as exc:
            logger.warning(
                "agent_tool_execution_error",
                extra={"tool": tool_name},
                exc_info=True,
            )
            return ToolResult(
                content={
                    "error": f"Lỗi khi thực thi công cụ '{tool_name}': {exc}"
                },
                is_error=True,
            )

    @staticmethod
    def _with_field_instruction(prompt: str, state: AgentState) -> str:
        """Lượt sinh section: prompt cuối (sửa JSON, tổng hợp cưỡng bức) phải nhắc cả mảng `fields`."""
        if not state.allowed_fields:
            return prompt
        return "\n\n".join((prompt, build_field_output_instruction(state.allowed_fields)))

    async def _attempt_json_repair(
        self,
        state: AgentState,
        *,
        raw_assistant_content: str,
        initial_parsed: ParsedAgentOutput,
    ) -> ParsedAgentOutput:
        """Nhắc LLM chuẩn hóa lại định dạng JSON 1 lần khi phản hồi kết luận bị lệch schema."""
        state.messages.append(
            {"role": "assistant", "content": raw_assistant_content or ""}
        )
        state.messages.append({"role": "user", "content": self._with_field_instruction(JSON_REPAIR_PROMPT, state)})

        repair_kwargs = self._build_llm_kwargs(
            state,
            name=f"agent_json_repair_step_{state.step}",
        )
        try:
            repair_res = await self._chat(
                state.messages,
                tools=None,
                **repair_kwargs,
            )
        except AgentLLMError:
            # Đã có câu trả lời (chỉ lệch định dạng) thì giữ lại, không đánh hỏng cả lượt
            if not initial_parsed.final_answer:
                raise
            logger.warning("agent_json_repair_llm_failed", exc_info=True)
            return initial_parsed
        state.step += 1

        repair_text = (repair_res.content or "").strip()
        if not repair_text:
            return initial_parsed

        state.messages.append({"role": "assistant", "content": repair_text})
        repaired = parse_agent_final_output(
            repair_text,
            state.working_memory,
            external_records=state.external_records,
            allowed_fields=state.allowed_fields,
        )
        # Khi không có `allowed_fields` thì fields_invalid luôn False: hành vi chat giữ nguyên
        if (repaired.is_valid_json and not repaired.fields_invalid) or not initial_parsed.final_answer:
            return repaired
        return initial_parsed

    async def _force_final_synthesis(
        self,
        state: AgentState,
        *,
        limit_reason: TerminationReason,
        t_run_start: float,
    ) -> AsyncIterator[dict[str, Any]]:
        """Nhánh chạm trần (Graceful Stop): buộc LLM tổng hợp kết quả cuối từ `working_memory`."""
        yield {
            "type": "step",
            "step": state.step,
            "phase": "force_final_synthesis",
            "message": (
                "Đã chạm ngưỡng giới hạn bước điều tra. "
                "Đang tổng hợp kết quả từ các bằng chứng đã thu thập..."
            ),
        }

        state.messages.append(
            {"role": "user", "content": self._with_field_instruction(FORCE_FINAL_SYNTHESIS_PROMPT, state)}
        )
        synth_kwargs = self._build_llm_kwargs(
            state,
            name=f"agent_force_final_step_{state.step}",
        )
        sent_messages = len(state.messages)
        synth_res = await self._chat(
            state.messages,
            tools=None,
            **synth_kwargs,
        )
        _record_usage(state, synth_res, sent_messages)
        if state.ttft_ms is None:
            state.ttft_ms = round((time.perf_counter() - t_run_start) * 1000.0, 2)

        state.step += 1

        parsed = parse_agent_final_output(
            synth_res.content,
            state.working_memory,
            external_records=state.external_records,
            allowed_fields=state.allowed_fields,
        )
        if state.allowed_fields and (not parsed.is_valid_json or parsed.fields_invalid):
            # Chỉ lượt sinh section: một nhịp sửa như các nhánh khác (tự nối câu trả lời vào lịch sử)
            parsed = await self._attempt_json_repair(
                state, raw_assistant_content=synth_res.content or "", initial_parsed=parsed
            )
        else:
            state.messages.append({"role": "assistant", "content": synth_res.content or ""})
        state.final_answer = parsed.final_answer
        state.parsed_evidences = parsed.evidences
        state.parsed_fields = parsed.fields
        state.fields_invalid = parsed.fields_invalid
        state.termination = limit_reason

        verify_event = _run_verification(state)
        if verify_event is not None:
            yield verify_event

        if state.final_answer:
            yield {"type": "token", "delta": state.final_answer}

    async def _run_step0_without_tools(
        self, state: AgentState
    ) -> AsyncIterator[dict[str, Any]]:
        """Thực thi Bước 0 (Call 2) ở chế độ streaming khi `AgentLoop` không được gắn công cụ."""
        yield {
            "type": "step",
            "step": 0,
            "phase": "thinking_step_0",
            "message": "Bước 0: Đang suy luận và phân tích yêu cầu với mô hình AI...",
        }

        collected_chunks: list[str] = []
        t_start = time.perf_counter()
        llm_kwargs = self._build_llm_kwargs(state, name="agent_step_0_call_2")

        try:
            if hasattr(self.llm, "stream"):
                try:
                    async for chunk in self.llm.stream(state.messages, **llm_kwargs):
                        if chunk.delta:
                            if state.ttft_ms is None:
                                state.ttft_ms = round(
                                    (time.perf_counter() - t_start) * 1000.0, 2
                                )
                            collected_chunks.append(chunk.delta)
                            state.final_answer = "".join(collected_chunks).strip()
                            yield {"type": "token", "delta": chunk.delta}
                except NotImplementedError:
                    res = await self.llm.chat(state.messages, **llm_kwargs)
                    if res.content:
                        state.ttft_ms = round(
                            (time.perf_counter() - t_start) * 1000.0, 2
                        )
                        collected_chunks.append(res.content)
                        state.final_answer = "".join(collected_chunks).strip()
                        yield {"type": "token", "delta": res.content}
            else:
                res = await self.llm.chat(state.messages, **llm_kwargs)
                if res.content:
                    state.ttft_ms = round(
                        (time.perf_counter() - t_start) * 1000.0, 2
                    )
                    collected_chunks.append(res.content)
                    state.final_answer = "".join(collected_chunks).strip()
                    yield {"type": "token", "delta": res.content}
        finally:
            state.final_answer = "".join(collected_chunks).strip()

        state.step = 1
        state.termination = TerminationReason.ANSWERED_FROM_CONTEXT

    @staticmethod
    def _build_llm_kwargs(state: AgentState, *, name: str) -> dict[str, Any]:
        """Khởi tạo bộ tham số gọi LLM kèm metadata liên kết Langfuse Trace/Span."""
        # Không ép enable_thinking: để LLMGateway lấy từ settings.llm_enable_thinking (.env)
        llm_kwargs: dict[str, Any] = {}
        if state.max_output_tokens:
            llm_kwargs["max_tokens"] = state.max_output_tokens
        if state.llm_step_timeout_s:
            llm_kwargs["timeout"] = state.llm_step_timeout_s
        # Gateway thật đo mốc thời gian (TTFT / first text / last text); gateway giả của test bỏ qua
        llm_kwargs["timing_sink"] = state.llm_timings
        if state.trace_id:
            llm_kwargs["trace_id"] = state.trace_id
            llm_kwargs["name"] = name
            if state.parent_observation_id:
                llm_kwargs["parent_observation_id"] = state.parent_observation_id
        return llm_kwargs
