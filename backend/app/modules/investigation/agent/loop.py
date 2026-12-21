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
import re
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
    calibrate_tool_ratio,
    estimate_context_tokens,
    estimate_tokens,
    estimate_tool_tokens,
    fit_search_view,
)
from app.modules.investigation.agent.parser import (
    ParsedAgentOutput,
    contains_tool_call_markup,
    parse_agent_final_output,
)
from app.modules.investigation.agent.planner import (
    PLAN_EXECUTE_PROMPT,
    PLAN_MAX_TOKENS,
    PLAN_PROMPT,
    PLANNING_TRIGGER_TOOLS,
    build_progress_note,
    build_unfinished_plan_note,
    parse_plan,
    render_plan,
    should_remind_unfinished,
)
from app.modules.investigation.agent.prompts import (
    FORCE_FINAL_SYNTHESIS_PROMPT,
    JSON_REPAIR_PROMPT,
    SYSTEM_PROMPT,
    TOOL_CALL_MARKUP_RETRY_PROMPT,
    TRUNCATED_REPAIR_PREFIX,
    UNGROUNDED_ANSWER_NOTICE,
    UNGROUNDED_RETRY_PROMPT,
    UNSUPPORTED_NUMBERS_CALC_ONLY_SUFFIX,
    UNSUPPORTED_NUMBERS_RETRY_PREFIX,
    UNSUPPORTED_NUMBERS_RETRY_SUFFIX,
    build_field_output_instruction,
    build_shared_prefix_messages,
)
from app.modules.investigation.agent.quote_utils import extract_numbers
from app.modules.investigation.agent.safety import wrap_untrusted_tool_content
from app.modules.investigation.agent.state import (
    AgentState,
    CalculationMemoryItem,
    ChunkMemoryItem,
    ExternalRecordMemoryItem,
)
from app.modules.investigation.agent.verifier import (
    annotate_unsupported_numbers,
    format_vn_number,
    verify_final_answer,
)
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.investigation.tools.query_cic import CIC_NEEDS_CONFIRMATION

logger = logging.getLogger(__name__)

CALCULATE_TOOL = "calculate"
HANDBOOK_TOOL = "read_handbook"
# Số mục cẩm nang tối đa mỗi lượt: chặn việc đọc cả mục lục cùng lúc (đốt hết ngân sách tra cứu)
MAX_HANDBOOK_READS_PER_STEP = 4
# Trần token đầu ra tối thiểu cho bước có bật suy luận (`agent_thinking_steps`)
THINKING_STEP_MAX_TOKENS = 4096
SEARCH_TOOLS = frozenset({"search_documents", "search_knowledge"})
DUPLICATE_SEARCH_MESSAGE = (
    "Truy vấn này trùng hệt một lần tìm trước trong phiên nên không chạy lại (kết quả sẽ y như cũ, "
    "không tính vào giới hạn tra cứu). Nếu chưa thấy thông tin cần tìm: đổi từ khóa (thuật ngữ kế toán "
    "tương đương, mã chỉ tiêu, tên mục thuyết minh), bỏ hoặc đổi `doc_id` sang tài liệu khác, hoặc dùng "
    "`list_documents` để xem hồ sơ còn tài liệu nào chưa tra."
)


def _search_key(tool_name: str, args: dict[str, Any]) -> str | None:
    """Khóa so trùng của một lệnh search hoặc `calculate`; None với tool khác.

    Search bỏ `top_k`; `calculate` chỉ xét biểu thức và biến (tên chỉ tiêu, kỳ, đơn vị không đổi kết quả).
    """
    if tool_name == CALCULATE_TOOL:
        expression = "".join(str(args.get("expression") or "").split())
        if not expression:
            return None
        raw_vars = args.get("variables")
        variables = {
            str(k): float(v) if isinstance(v, (int, float)) else str(v)
            for k, v in (raw_vars.items() if isinstance(raw_vars, dict) else ())
        }
        return f"{tool_name}:{expression}:{json.dumps(variables, ensure_ascii=False, sort_keys=True)}"
    if tool_name not in SEARCH_TOOLS:
        return None
    norm = {
        k: " ".join(str(v).lower().split())
        for k, v in sorted(args.items())
        if k != "top_k" and v is not None and str(v).strip()
    }
    return f"{tool_name}:{json.dumps(norm, ensure_ascii=False, sort_keys=True)}"


def _duplicate_calc_message(state: AgentState, args: dict[str, Any]) -> str:
    """Trả lại kết quả đã có thay vì tính lại, để model không lặp một phép tính đến hết số bước."""
    key = _search_key(CALCULATE_TOOL, args)
    for calc in state.calculations:
        if _search_key(CALCULATE_TOOL, {"expression": calc.expression, "variables": calc.variables}) == key:
            value = f"{calc.result:.4f}".rstrip("0").rstrip(".")
            return (
                f"Phép tính này đã có kết quả trong phiên: {value} {calc.unit or ''}".rstrip()
                + ". Không tính lại; hãy tính chỉ tiêu còn thiếu hoặc kết luận."
            )
    return "Phép tính này trùng hệt một lần gọi trước. Dùng kết quả đã có, hoặc sửa biểu thức nếu lần trước báo lỗi."


# Phản hồi rỗng (không chữ, không gọi tool) là lỗi thoáng qua của nhà cung cấp: gọi lại tối đa từng này lần
MAX_EMPTY_RESPONSE_RETRIES = 2

_TOOL_DISPLAY_MESSAGES: dict[str, str] = {
    "list_documents": "Đang tra cứu danh mục tài liệu...",
    "search_documents": "Đang tìm kiếm thông tin trong hồ sơ doanh nghiệp...",
    "search_knowledge": "Đang tra cứu quy định và kho tri thức nội bộ...",
    "read_handbook": "Đang đọc cẩm nang nghiệp vụ...",
    "query_cic": "Đang truy vấn báo cáo tín dụng trên hệ thống CIC...",
    "query_t24": "Đang tra cứu số dư và dòng tiền trên Core Banking T24...",
    "calculate": "Đang thực hiện phép tính tài chính...",
}


def _build_thinking_step_message(step: int) -> str:
    """Tạo thông điệp hiển thị trên UI cho từng bước suy luận; `step` đếm từ 0, người dùng thấy từ 1."""
    if step == 0:
        return "Bước 1: Đang suy luận và phân tích yêu cầu với mô hình AI..."
    return f"Bước {step + 1}: Đang đối chiếu dữ liệu và suy luận bước tiếp theo..."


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


_EXTERNAL_TOOLS = frozenset({"query_cic", "query_t24"})


def _external_numbers(state: AgentState) -> list[float]:
    """Mọi số trong kết quả `query_cic` / `query_t24` của phiên (để không báo nhầm là số không có nguồn)."""
    numbers: list[float] = []
    for msg in state.messages:
        if msg.get("role") == "tool" and msg.get("name") in _EXTERNAL_TOOLS:
            numbers.extend(extract_numbers(str(msg.get("content") or "")))
    return numbers


def _known_numbers(state: AgentState) -> list[float]:
    """Mọi số model đã được cung cấp: kết quả công cụ, đoạn tài liệu đã thu thập, câu hỏi, thông tin hồ sơ và
    hội thoại trước. Đoạn tài liệu lấy từ `working_memory` để vẫn đủ khi nội dung tool bị rút gọn hoặc khi chạy
    tiếp từ checkpoint.

    Bỏ system prompt gốc (số trong ví dụ) và các lời nhắc của hệ thống sau khi agent bắt đầu chạy (có thể nhắc
    lại chính số đang bị nghi).
    """
    numbers: list[float] = []
    started = False
    for msg in state.messages:
        content = str(msg.get("content") or "")
        if msg.get("role") == "tool":
            started = True
            numbers.extend(extract_numbers(content))
        elif msg.get("tool_calls"):
            started = True
        elif not started:
            numbers.extend(extract_numbers(content.replace(SYSTEM_PROMPT, " ")))
    for item in state.working_memory.values():
        numbers.extend(extract_numbers(item.quote))
    return numbers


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
            external_numbers=_external_numbers(state),
            known_numbers=_known_numbers(state),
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


# Số dòng tối đa liệt kê trong lời nhắc sửa số liệu
_MAX_UNSUPPORTED_LISTED = 8


def _unsupported_numbers(state: AgentState) -> list[dict[str, Any]]:
    """Số trong câu trả lời chat không có trong nguồn được trích lẫn kết quả `calculate` (theo bộ kiểm chứng)."""
    if state.allowed_fields is not None or not state.verification:
        return []
    return list(state.verification.get("unsupported_numbers") or [])


def _unsupported_retry_prompt(
    items: list[dict[str, Any]], suffix: str = UNSUPPORTED_NUMBERS_RETRY_SUFFIX
) -> str:
    listed = [
        f"- {format_vn_number(float(it['number']))} trong câu: \"{str(it.get('sentence') or '')[:160]}\""
        for it in items[:_MAX_UNSUPPORTED_LISTED]
    ]
    return UNSUPPORTED_NUMBERS_RETRY_PREFIX + "\n".join(listed) + suffix


def _annotate_unsupported(state: AgentState) -> None:
    """Còn số không đối chiếu được (hết lượt sửa / hết ngân sách): gắn cảnh báo ngay tại dòng chứa số."""
    items = _unsupported_numbers(state)
    if items:
        state.final_answer = annotate_unsupported_numbers(state.final_answer, items)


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


# Khoảng chừa khi tính trần đầu ra của lần gọi kết luận (số token prompt chỉ là ước lượng)
_FINAL_OUTPUT_MARGIN_TOKENS = 512


def _final_output_tokens(state: AgentState) -> int:
    """Trần đầu ra cho lần gọi kết luận (không gửi tool): nới lên `agent_final_max_tokens` nếu context còn chỗ."""
    s = get_settings()
    base = state.max_output_tokens or s.llm_max_tokens
    wanted = max(base, s.agent_final_max_tokens)
    if s.llm_context_window <= 0:
        return wanted
    room = s.llm_context_window - estimate_context_tokens(state, []) - _FINAL_OUTPUT_MARGIN_TOKENS
    return max(base, min(wanted, room))


_CITATION_MARK_RE = re.compile(r"\[\d+\]")


def _is_ungrounded(state: AgentState, parsed: ParsedAgentOutput) -> bool:
    """Câu trả lời chat có đánh số trích dẫn nhưng không còn bằng chứng hợp lệ nào (chunk_id bịa/không tồn tại)."""
    return (
        state.allowed_fields is None
        and not parsed.evidences
        and bool(_CITATION_MARK_RE.search(parsed.final_answer or ""))
    )


def _is_truncated(res: ChatResult) -> bool:
    return (res.finish_reason or "").lower() == "length"


def _record_usage(state: AgentState, res: ChatResult, sent_messages: int) -> None:
    prompt_tokens = res.usage.prompt_tokens
    if prompt_tokens > 0:
        calibrate_tool_ratio(state, prompt_tokens, sent_messages)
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
            measure=lambda v: estimate_tool_tokens(
                wrap_untrusted_tool_content(tool_name, v), state.tool_chars_per_token
            ),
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
            settings = get_settings()
            if current_step < settings.agent_thinking_steps:
                llm_kwargs["enable_thinking"] = True
                # Token suy luận tính chung vào max_tokens: nới trần để không cắt mất lệnh gọi tool
                llm_kwargs["max_tokens"] = max(
                    llm_kwargs.get("max_tokens") or settings.llm_max_tokens, THINKING_STEP_MAX_TOKENS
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

                # Pha 1: chia ngân sách gọi tool theo thứ tự; phần vượt ngân sách bị bỏ qua (trả lỗi cho LLM).
                # `calculate` có ngân sách riêng, không ăn vào ngân sách tra cứu.
                lookup_left = max(0, state.max_tool_calls - state.lookup_calls)
                calc_left = max(0, state.max_calculate_calls - state.calculate_calls)
                runnable: list[tuple[int, Any, dict[str, Any], Any]] = []
                handbook_left = MAX_HANDBOOK_READS_PER_STEP
                handbook_skipped: set[int] = set()
                duplicate_skipped: set[int] = set()
                for idx, tc in enumerate(res.tool_calls):
                    is_calc = tc.name == CALCULATE_TOOL
                    search_key = _search_key(tc.name, tc.arguments if isinstance(tc.arguments, dict) else {})
                    if search_key is not None and search_key in state.search_keys:
                        duplicate_skipped.add(idx)
                        continue
                    if tc.name == HANDBOOK_TOOL:
                        if handbook_left <= 0:
                            handbook_skipped.add(idx)
                            continue
                        handbook_left -= 1
                    if is_calc:
                        if calc_left <= 0:
                            continue
                        calc_left -= 1
                    else:
                        if lookup_left <= 0:
                            continue
                        lookup_left -= 1
                    tc_args = tc.arguments if isinstance(tc.arguments, dict) else {}
                    yield {
                        "type": "step",
                        "step": state.step,
                        "phase": "tool_execution",
                        "tool": tc.name,
                        "message": _build_tool_execution_message(tc.name, tc_args),
                    }
                    tool_span = _start_tool_span(state, tc.name, tc_args)
                    state.tool_calls_count += 1
                    if is_calc:
                        state.calculate_calls += 1
                    if search_key is not None:
                        state.search_keys.add(search_key)
                    runnable.append((idx, tc, tc_args, tool_span))

                # Pha 2: các tool đều read-only và tự mở session riêng -> chạy đồng thời
                outcomes: dict[int, ToolResult] = {}
                if runnable:
                    t_batch = time.perf_counter()
                    try:
                        results = await asyncio.gather(
                            *(self._execute_single_tool(tc.name, args) for _, tc, args, _ in runnable)
                        )
                    finally:
                        state.tool_ms += (time.perf_counter() - t_batch) * 1000.0
                    for (idx, _tc, _args, tool_span), tool_res in zip(runnable, results, strict=True):
                        outcomes[idx] = tool_res
                        _end_tool_span(tool_span, tool_res)

                # Pha 3: ghi kết quả tuần tự đúng thứ tự tool_calls (working_memory và cắt context phụ thuộc thứ tự)
                for idx, tc in enumerate(res.tool_calls):
                    tool_res = outcomes.get(idx)
                    if tool_res is None:
                        if idx in duplicate_skipped:
                            message = (
                                _duplicate_calc_message(state, tc.arguments)
                                if tc.name == CALCULATE_TOOL
                                else DUPLICATE_SEARCH_MESSAGE
                            )
                        elif idx in handbook_skipped:
                            message = (
                                f"Mỗi lượt chỉ đọc tối đa {MAX_HANDBOOK_READS_PER_STEP} mục cẩm nang. Chỉ đọc các mục "
                                "liên quan trực tiếp tới câu hỏi; đọc thêm ở lượt sau nếu thật sự cần."
                            )
                        else:
                            limit = (
                                state.max_calculate_calls if tc.name == CALCULATE_TOOL else state.max_tool_calls
                            )
                            message = (
                                "Đã chạm giới hạn số lần gọi công cụ tối đa trong phiên điều tra "
                                f"({limit}). Không thể thực thi thêm '{tc.name}'."
                            )
                        skipped_payload = {"error": message}
                        state.messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": tc.id,
                                "name": tc.name,
                                "content": json.dumps(skipped_payload, ensure_ascii=False),
                            }
                        )
                        continue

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

                # Lập kế hoạch một lần, ngay sau lượt đọc cẩm nang đầu tiên; sau đó nối tiến độ mỗi lượt
                read_guide = any(
                    tc.name in PLANNING_TRIGGER_TOOLS and idx in outcomes and not outcomes[idx].is_error
                    for idx, tc in enumerate(res.tool_calls)
                )
                if read_guide and not state.plan_attempted and get_settings().agent_planning_enabled:
                    async for ev in self._make_plan(state, tool_specs):
                        yield ev
                elif state.plan_steps and outcomes:
                    state.messages.append({"role": "user", "content": build_progress_note(state)})

                # Ranh giới bước: mọi tool_calls đã có kết quả nên trạng thái đủ để chạy tiếp
                if self.on_checkpoint is not None:
                    await self.on_checkpoint(state)
                continue

            # Trường hợp B: LLM không gọi Tool nữa -> Phản hồi kết luận cuối cùng
            if not (res.content or "").strip() and not _is_truncated(res):
                # Rỗng hoàn toàn: gọi lại cùng ngữ cảnh (không tính là một bước); vẫn rỗng thì coi như LLM gián đoạn
                state.step -= 1
                state.empty_responses += 1
                logger.warning(
                    "agent_empty_response",
                    extra={"run_id": str(state.run_id), "attempt": state.empty_responses},
                )
                if state.empty_responses > MAX_EMPTY_RESPONSE_RETRIES:
                    raise AgentLLMError("Mô hình trả về phản hồi rỗng nhiều lần")
                continue
            # Model viết lệnh gọi tool thành chữ (nhà cung cấp không tách được): không coi là câu trả lời,
            # nhắc một lần để gọi tool đúng cách hoặc trả lời cuối. Lần sau parser bỏ phần cú pháp thô.
            if (
                contains_tool_call_markup(res.content)
                and not state.markup_retried
                and state.check_limits() is None
                and self._context_has_room(state, tool_specs, MIN_TOOL_ROUND_TOKENS)
            ):
                state.markup_retried = True
                logger.warning("agent_tool_call_markup_retry", extra={"run_id": str(state.run_id)})
                state.messages.append({"role": "assistant", "content": res.content or ""})
                state.messages.append({"role": "user", "content": TOOL_CALL_MARKUP_RETRY_PROMPT})
                continue
            # Kế hoạch còn phép tính chưa làm và còn ngân sách -> nhắc một lần rồi cho chạy tiếp
            if (
                should_remind_unfinished(state)
                and not _is_truncated(res)
                and state.check_limits() is None
                and self._context_has_room(state, tool_specs, MIN_TOOL_ROUND_TOKENS)
            ):
                state.plan_reminded = True
                state.messages.append({"role": "assistant", "content": res.content or ""})
                state.messages.append({"role": "user", "content": build_unfinished_plan_note(state)})
                continue

            parsed = parse_agent_final_output(
                res.content,
                state.working_memory,
                external_records=state.external_records,
                allowed_fields=state.allowed_fields,
            )

            truncated = _is_truncated(res)
            # Nếu đã có gọi tool, còn ngân sách bước, nhưng LLM trả lệch JSON (hoặc thiếu/hỏng `fields`) -> nhắc chuẩn hóa 1 nhịp.
            # Câu trả lời bị cắt vì quá dài thì luôn viết lại (không gọi tool nên không tính ngân sách tool/bước).
            if (
                (not parsed.is_valid_json or parsed.fields_invalid)
                and state.tool_calls_count > 0
                and state.check_limits() is None
                and self._context_has_room(state, tool_specs, estimate_tokens(res.content or ""))
            ) or (truncated and self._fits_hard_limit(state, res.content or "")):
                parsed = await self._attempt_json_repair(
                    state,
                    raw_assistant_content=res.content,
                    initial_parsed=parsed,
                    truncated=truncated,
                )
            else:
                state.messages.append(
                    {"role": "assistant", "content": res.content or ""}
                )

            ungrounded = _is_ungrounded(state, parsed)
            if (
                ungrounded
                and not state.grounding_retried
                and state.check_limits() is None
                and self._context_has_room(state, tool_specs, MIN_TOOL_ROUND_TOKENS)
            ):
                # Trích dẫn bịa: bắt tra cứu lại một lần (câu trả lời đã được nối vào lịch sử ở trên)
                state.grounding_retried = True
                logger.warning("agent_ungrounded_answer_retry", extra={"run_id": str(state.run_id)})
                state.messages.append({"role": "user", "content": UNGROUNDED_RETRY_PROMPT})
                continue
            if ungrounded:
                parsed.final_answer = UNGROUNDED_ANSWER_NOTICE
                parsed.insufficient_evidence = True

            state.final_answer = parsed.final_answer
            state.parsed_evidences = parsed.evidences
            state.parsed_fields = parsed.fields
            state.fields_invalid = parsed.fields_invalid

            verify_event = _run_verification(state)
            if verify_event is not None:
                yield verify_event

            unsupported = _unsupported_numbers(state)
            if (
                unsupported
                and not state.verify_retried
                and state.check_limits() is None
                and self._context_has_room(state, tool_specs, MIN_TOOL_ROUND_TOKENS)
            ):
                # Một lượt sửa: model tra lại / tính lại hoặc bỏ các số không có nguồn rồi trả lời lại
                state.verify_retried = True
                logger.warning(
                    "agent_unsupported_numbers_retry",
                    extra={"run_id": str(state.run_id), "count": len(unsupported)},
                )
                state.messages.append({"role": "user", "content": _unsupported_retry_prompt(unsupported)})
                continue
            _annotate_unsupported(state)

            if parsed.insufficient_evidence:
                state.termination = TerminationReason.INSUFFICIENT_EVIDENCE
            elif state.tool_calls_count == 0:
                state.termination = TerminationReason.ANSWERED_FROM_CONTEXT
            else:
                state.termination = TerminationReason.GOAL_REACHED

            if state.final_answer:
                yield {"type": "token", "delta": state.final_answer}
            return

    async def _make_plan(
        self, state: AgentState, tool_specs: list[dict[str, Any]]
    ) -> AsyncIterator[dict[str, Any]]:
        """Gọi model (không gửi tool) để lập kế hoạch; lỗi hay JSON hỏng thì bỏ qua, vòng lặp chạy như cũ."""
        state.plan_attempted = True
        if state.check_limits() is not None or not self._context_has_room(state, [], PLAN_MAX_TOKENS):
            return
        yield {
            "type": "step",
            "step": state.step,
            "phase": "planning",
            "message": "Đang lập kế hoạch thẩm định theo cẩm nang...",
        }
        planning_messages = [*state.messages, {"role": "user", "content": PLAN_PROMPT}]
        try:
            res = await self._chat(
                planning_messages,
                **self._build_llm_kwargs(state, name=f"agent_plan_step_{state.step}", max_tokens=PLAN_MAX_TOKENS),
            )
        except AgentLLMError:
            logger.warning("agent_plan_failed", extra={"run_id": str(state.run_id)}, exc_info=True)
            return
        _record_usage(state, res, len(planning_messages))
        steps = parse_plan(res.content)
        if not steps:
            logger.warning("agent_plan_unparsable", extra={"run_id": str(state.run_id)})
            return
        state.plan_steps = steps
        state.messages.extend(
            [
                {"role": "user", "content": PLAN_PROMPT},
                {"role": "assistant", "content": render_plan(steps)},
                {"role": "user", "content": PLAN_EXECUTE_PROMPT},
            ]
        )

    @staticmethod
    def _context_has_room(
        state: AgentState, tool_specs: list[dict[str, Any]], extra_tokens: int
    ) -> bool:
        limits = _context_limits(state.max_output_tokens)
        if limits is None:
            return True
        return estimate_context_tokens(state, tool_specs) + extra_tokens <= limits[0]

    @staticmethod
    def _fits_hard_limit(state: AgentState, raw_answer: str) -> bool:
        limits = _context_limits(state.max_output_tokens)
        if limits is None:
            return True
        used = estimate_context_tokens(state, []) + estimate_tokens(raw_answer + JSON_REPAIR_PROMPT)
        return used <= limits[1]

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
        truncated: bool = False,
    ) -> ParsedAgentOutput:
        """Nhắc LLM chuẩn hóa lại định dạng JSON 1 lần khi phản hồi kết luận bị lệch schema hoặc bị cắt."""
        state.messages.append(
            {"role": "assistant", "content": raw_assistant_content or ""}
        )
        prompt = (TRUNCATED_REPAIR_PREFIX + JSON_REPAIR_PROMPT) if truncated else JSON_REPAIR_PROMPT
        state.messages.append({"role": "user", "content": self._with_field_instruction(prompt, state)})

        repair_kwargs = self._build_llm_kwargs(
            state,
            name=f"agent_json_repair_step_{state.step}",
            max_tokens=_final_output_tokens(state),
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
        # Bản viết lại vẫn hỏng cú pháp nhưng còn nhặt được bằng chứng có thật, bản đầu thì không có:
        # giữ bản viết lại, nếu không guard trích dẫn sẽ thay cả câu trả lời đúng bằng thông báo lỗi
        if repaired.final_answer and repaired.evidences and not initial_parsed.evidences and not repaired.fields_invalid:
            return repaired
        # Bản đầu bị cắt (thường mất evidences): bản viết lại vẫn parse được câu trả lời thì ưu tiên bản viết lại
        if truncated and not _is_truncated(repair_res) and repaired.final_answer:
            return repaired
        return initial_parsed

    async def _recalculate_unsupported(self, state: AgentState, items: list[dict[str, Any]]) -> None:
        """Đã ép kết luận mà còn số không có nguồn: mở riêng `calculate` cho model tính lại rồi viết lại một lần.

        Bản viết lại chỉ được nhận khi có trích dẫn thật và ít số không nguồn hơn; lỗi gì cũng giữ bản cũ.
        """
        calc_tool = self.tools.get(CALCULATE_TOOL)
        if calc_tool is None or not self._fits_hard_limit(state, ""):
            return
        before = (state.final_answer, state.parsed_evidences, state.verification)
        state.messages.append(
            {
                "role": "user",
                "content": _unsupported_retry_prompt(items, UNSUPPORTED_NUMBERS_CALC_ONLY_SUFFIX),
            }
        )
        specs = [calc_tool.spec()]
        try:
            sent = len(state.messages)
            res = await self._chat(
                state.messages,
                tools=specs,
                **self._build_llm_kwargs(state, name=f"agent_recalculate_step_{state.step}"),
            )
            _record_usage(state, res, sent)
            calls = [tc for tc in res.tool_calls or [] if tc.name == CALCULATE_TOOL]
            calls = calls[: max(0, state.max_calculate_calls - state.calculate_calls)]
            if calls:
                state.messages.append(
                    {
                        "role": "assistant",
                        "content": res.content or "",
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.name,
                                    "arguments": json.dumps(
                                        tc.arguments if isinstance(tc.arguments, dict) else {}, ensure_ascii=False
                                    ),
                                },
                            }
                            for tc in calls
                        ],
                    }
                )
                for tc in calls:
                    args = tc.arguments if isinstance(tc.arguments, dict) else {}
                    span = _start_tool_span(state, tc.name, args)
                    state.tool_calls_count += 1
                    state.calculate_calls += 1
                    tool_res = await self._execute_single_tool(tc.name, args)
                    _end_tool_span(span, tool_res)
                    state.messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "name": tc.name,
                            "content": _prepare_tool_message(state, tc.name, tool_res, specs),
                        }
                    )
            else:
                state.messages.append({"role": "assistant", "content": res.content or ""})
            state.messages.append({"role": "user", "content": FORCE_FINAL_SYNTHESIS_PROMPT})
            sent = len(state.messages)
            final = await self._chat(
                state.messages,
                tools=None,
                **self._build_llm_kwargs(
                    state,
                    name=f"agent_recalculate_final_step_{state.step}",
                    max_tokens=_final_output_tokens(state),
                ),
            )
            _record_usage(state, final, sent)
        except AgentLLMError:
            logger.warning("agent_recalculate_failed", exc_info=True)
            return
        state.messages.append({"role": "assistant", "content": final.content or ""})
        parsed = parse_agent_final_output(
            final.content,
            state.working_memory,
            external_records=state.external_records,
            allowed_fields=state.allowed_fields,
        )
        if not parsed.is_valid_json or not parsed.final_answer or not parsed.evidences or _is_truncated(final):
            return
        state.final_answer, state.parsed_evidences = parsed.final_answer, parsed.evidences
        _run_verification(state)
        if len(_unsupported_numbers(state)) >= len(items):
            state.final_answer, state.parsed_evidences, state.verification = before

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
            max_tokens=_final_output_tokens(state),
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
        truncated = _is_truncated(synth_res)
        # Lượt sinh section luôn được sửa; lượt chat chỉ sửa khi request sửa còn nằm trong trần cứng
        if (state.allowed_fields and (truncated or not parsed.is_valid_json or parsed.fields_invalid)) or (
            (truncated or not parsed.is_valid_json)
            and self._fits_hard_limit(state, synth_res.content or "")
        ):
            # Một nhịp sửa như các nhánh khác (tự nối câu trả lời vào lịch sử)
            parsed = await self._attempt_json_repair(
                state,
                raw_assistant_content=synth_res.content or "",
                initial_parsed=parsed,
                truncated=truncated,
            )
        else:
            state.messages.append({"role": "assistant", "content": synth_res.content or ""})
        if _is_ungrounded(state, parsed):
            # Hết ngân sách nên không tra cứu lại được: không hiển thị số liệu không có nguồn
            parsed.final_answer = UNGROUNDED_ANSWER_NOTICE
            parsed.insufficient_evidence = True
            limit_reason = TerminationReason.INSUFFICIENT_EVIDENCE
        state.final_answer = parsed.final_answer
        state.parsed_evidences = parsed.evidences
        state.parsed_fields = parsed.fields
        state.fields_invalid = parsed.fields_invalid
        state.termination = limit_reason

        verify_event = _run_verification(state)
        if verify_event is not None:
            yield verify_event
        unsupported = _unsupported_numbers(state)
        if unsupported and not state.verify_retried and limit_reason is not TerminationReason.TIMEOUT:
            state.verify_retried = True
            await self._recalculate_unsupported(state, unsupported)
        _annotate_unsupported(state)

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
            "message": "Bước 1: Đang suy luận và phân tích yêu cầu với mô hình AI...",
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
    def _build_llm_kwargs(
        state: AgentState, *, name: str, max_tokens: int | None = None
    ) -> dict[str, Any]:
        """Khởi tạo bộ tham số gọi LLM kèm metadata liên kết Langfuse Trace/Span."""
        # Không ép enable_thinking: để LLMGateway lấy từ settings.llm_enable_thinking (.env)
        llm_kwargs: dict[str, Any] = {}
        if max_tokens:
            llm_kwargs["max_tokens"] = max_tokens
        elif state.max_output_tokens:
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
