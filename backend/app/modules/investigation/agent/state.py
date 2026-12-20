"""Trạng thái một lượt điều tra (AgentState) và bộ nhớ tạm (Working Memory) cho Phase 1 ReAct Agent."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.core.enums import TerminationReason
from app.infrastructure.llm_gateway.types import CallTiming


@dataclass(slots=True)
class ChunkMemoryItem:
    """Bằng chứng văn bản thu thập được từ tool `search_documents` trong phiên điều tra."""

    chunk_id: uuid.UUID
    content_id: uuid.UUID
    doc_id: uuid.UUID
    doc_title: str
    document_type: str | None
    source_scope: str  # "workspace" (hồ sơ vay) hoặc "knowledge" (quy định nội bộ)
    page_number: int | None
    quote: str  # Nội dung chunk_text nguyên văn
    distance: float | None = None


@dataclass(slots=True)
class CalculationMemoryItem:
    """Bằng chứng tính toán thu thập được từ tool `calculate` trong phiên điều tra."""

    formula_name: str
    expression: str
    variables: dict[str, float]
    result: float
    unit: str | None = None
    period: str | None = None


@dataclass(slots=True)
class ExternalRecordMemoryItem:
    """Bằng chứng truy vấn hệ thống ngoài (CIC / T24) đã ghi nhận vào `external_query_records`."""

    record_id: uuid.UUID
    system_code: str  # "CIC" hoặc "T24"
    lookup_key: str  # tax_code hoặc cif_code
    summary_quote: str  # Tóm tắt ngắn kết quả để điền quote_snippet mặc định nếu LLM bỏ trống
    response_status: str = "SUCCESS"


@dataclass(slots=True)
class ParsedCitation:
    """Trích dẫn đã qua bước kiểm tra đối chiếu với `working_memory` hoặc `external_records`."""

    quote_snippet: str
    chunk_id: uuid.UUID | None = None
    external_query_record_id: uuid.UUID | None = None

    def __post_init__(self) -> None:
        if (self.chunk_id is None) == (self.external_query_record_id is None):
            raise ValueError(
                "ParsedCitation bắt buộc có đúng 1 trong 2 trường: chunk_id hoặc external_query_record_id."
            )


@dataclass(slots=True)
class ParsedEvidence:
    """Bằng chứng đã qua bước parse & guardrail, sẵn sàng lưu xuống CSDL."""

    extracted_content: str
    reasoning_notes: str | None
    confidence_score: float | None
    citations: list[ParsedCitation] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class FieldSpec:
    """Một ô cần trích xuất trong lượt sinh section (không phụ thuộc module `appraisal`).

    `layout`: "SINGLE" (một giá trị), "PERIOD" (theo kỳ), "LIST" (theo dòng `row`).
    """

    code: str
    name: str
    layout: str
    data_type: str
    hint: str | None = None
    options: tuple[str, ...] = ()


@dataclass(slots=True)
class ParsedFieldValue:
    """Một ô do agent trả về sau khi parse. `evidence` là None nếu không có trích dẫn hợp lệ."""

    code: str
    period: str | None
    row: int | None
    raw_value: str
    evidence: ParsedEvidence | None = None
    raw_snippets: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class AgentBudget:
    """Ngân sách riêng cho một lượt (mặc định lấy từ cấu hình chat nếu không truyền)."""

    max_steps: int
    max_tool_calls: int
    timeout_s: float
    max_output_tokens: int | None = None  # None = settings.llm_max_tokens
    llm_step_timeout_s: float | None = None  # None = settings.agent_llm_step_timeout_seconds


@dataclass
class AgentState:
    run_id: uuid.UUID
    workspace_id: uuid.UUID
    user_query: str
    max_steps: int
    deadline_monotonic: float  # NFR-001: giới hạn thời gian, dừng an toàn
    max_tool_calls: int = 7
    messages: list[dict[str, Any]] = field(default_factory=list)
    step: int = 0
    tool_calls_count: int = 0  # mọi lần gọi tool, kể cả `calculate`
    calculate_calls: int = 0  # số lần gọi `calculate` (không tính vào `max_tool_calls`)
    max_calculate_calls: int = 30
    # Kế hoạch do model lập sau khi đọc cẩm nang (xem `agent/planner.py`)
    plan_steps: list[dict[str, Any]] | None = None
    plan_attempted: bool = False
    plan_reminded: bool = False
    # Đã bắt tra cứu lại một lần vì câu trả lời trích dẫn chunk_id không tồn tại
    grounding_retried: bool = False
    # Đã cho model một lượt sửa các số bộ kiểm chứng không đối chiếu được với nguồn
    verify_retried: bool = False
    # Đã nhắc một lần vì model viết lệnh gọi tool thành chữ thay vì gọi qua function calling
    markup_retried: bool = False
    # Khóa (tool + tham số chuẩn hóa) của các lệnh search đã chạy: lệnh trùng không chạy lại, không tốn ngân sách
    search_keys: set[str] = field(default_factory=set)
    empty_responses: int = 0  # số lần LLM trả về rỗng (không chữ, không gọi tool)
    working_memory: dict[str, ChunkMemoryItem] = field(default_factory=dict)
    external_records: dict[str, ExternalRecordMemoryItem] = field(default_factory=dict)
    calculations: list[CalculationMemoryItem] = field(default_factory=list)
    parsed_evidences: list[ParsedEvidence] = field(default_factory=list)
    # Chỉ dùng khi sinh section (None = chat thường, không thay đổi hành vi)
    allowed_fields: list[FieldSpec] | None = None
    parsed_fields: list[ParsedFieldValue] = field(default_factory=list)
    fields_invalid: bool = False
    max_output_tokens: int | None = None
    llm_step_timeout_s: float | None = None
    termination: TerminationReason | None = None
    final_answer: str = ""
    verification: dict[str, Any] | None = None  # Kết quả bước VERIFYING (chỉ quan sát)
    ttft_ms: float | None = None
    # Số đo hiệu năng (trang Hiệu năng AI): mốc từng lần gọi LLM + tổng thời gian chạy tool. Không lưu checkpoint.
    llm_timings: list[CallTiming] = field(default_factory=list)
    tool_ms: float = 0.0
    # Theo dõi context (không lưu checkpoint: nạp lại thì ước lượng từ số ký tự)
    last_prompt_tokens: int = 0  # usage.prompt_tokens của lần gọi gần nhất
    measured_messages: int = 0  # số message đã nằm trong lần gọi đó
    peak_prompt_tokens: int = 0
    context_trimmed_chunks: int = 0
    tool_chars_per_token: float | None = None  # tự đo từ usage; None = dùng TOOL_CHARS_PER_TOKEN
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
        max_tool_calls: int = 7,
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
            max_tool_calls=max_tool_calls,
            messages=list(base_messages) if base_messages is not None else [],
            trace_id=trace_id,
            parent_observation_id=parent_observation_id,
        )

    @property
    def lookup_calls(self) -> int:
        """Số lần gọi tool tra cứu (trừ `calculate`): đại lượng bị giới hạn bởi `max_tool_calls`."""
        return self.tool_calls_count - self.calculate_calls

    def check_limits(self) -> TerminationReason | None:
        if self.step >= self.max_steps or self.lookup_calls >= self.max_tool_calls:
            return TerminationReason.MAX_STEPS_EXCEEDED
        if time.monotonic() >= self.deadline_monotonic:
            return TerminationReason.TIMEOUT
        return None
