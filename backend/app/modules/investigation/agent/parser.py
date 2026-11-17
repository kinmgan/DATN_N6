"""Bộ phân tích đầu ra (Output Parser) & Guardrail chống bịa đặt trích dẫn cho ReAct Agent Phase 1.

Nhiệm vụ chính:
1. Bóc tách linh hoạt JSON kết luận cuối cùng từ phản hồi của LLM (xử lý thẻ `<think>...</think>` của Qwen3,
   khối markdown ```json ... ```, hoặc văn bản thừa bao quanh JSON).
2. Kiểm tra Guardrail (Strict Citation Grounding):
   - Đối chiếu từng `chunk_id` trong `evidences[].citations[]` với `state.working_memory`.
   - Tự động loại bỏ mọi `citation` có `chunk_id` không hợp lệ hoặc không tồn tại trong `working_memory`
     (chống hallucination / bịa nguồn và đảm bảo khóa ngoại `document_chunks.chunk_id` trong PostgreSQL).
   - Chỉ giữ lại các `ParsedEvidence` có ít nhất 1 `ParsedCitation` hợp lệ (tuân thủ quan hệ `Evidence 1 : 1..* Citation`).
3. Cung cấp cơ chế Fallback an toàn khi LLM trả lệch định dạng JSON để không bao giờ làm gãy phiên chat.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.modules.investigation.agent.state import (
    ChunkMemoryItem,
    ParsedCitation,
    ParsedEvidence,
)

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", flags=re.DOTALL | re.IGNORECASE)
_UNCLOSED_THINK_RE = re.compile(r"^\s*<think>.*$", flags=re.DOTALL | re.IGNORECASE)
_FENCED_JSON_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", flags=re.DOTALL | re.IGNORECASE)

_INSUFFICIENT_HINTS = (
    "hồ sơ hiện tại không có thông tin",
    "không tìm thấy thông tin trong hồ sơ",
    "chưa có tài liệu",
    "không đủ bằng chứng",
    "không có dữ liệu trong hồ sơ",
)


class CitationItemSchema(BaseModel):
    """Schema Pydantic cho 1 trích dẫn do LLM sinh ra."""

    chunk_id: str
    quote_snippet: str = ""


class EvidenceItemSchema(BaseModel):
    """Schema Pydantic cho 1 bằng chứng do LLM sinh ra."""

    extracted_content: str
    reasoning_notes: str | None = None
    confidence_score: float | None = None
    citations: list[CitationItemSchema] = Field(default_factory=list)


class AgentFinalOutputSchema(BaseModel):
    """Schema Pydantic cho JSON kết luận cuối cùng của Agent."""

    final_answer: str
    insufficient_evidence: bool = False
    evidences: list[EvidenceItemSchema] = Field(default_factory=list)


@dataclass(slots=True)
class ParsedAgentOutput:
    """Kết quả đầu ra sau khi qua Output Parser & Guardrail."""

    final_answer: str
    insufficient_evidence: bool = False
    evidences: list[ParsedEvidence] = field(default_factory=list)
    is_valid_json: bool = False
    dropped_citation_ids: list[str] = field(default_factory=list)


def strip_thinking_tags(raw_text: str) -> str:
    """Loại bỏ các khối `<think>...</think>` khỏi văn bản phản hồi của mô hình."""
    if not raw_text:
        return ""
    cleaned = _THINK_BLOCK_RE.sub("", raw_text)
    if "<think>" in cleaned.lower() and "</think>" not in cleaned.lower():
        cleaned = _UNCLOSED_THINK_RE.sub("", cleaned)
    return cleaned.strip()


def extract_json_object(raw_text: str) -> dict[str, Any] | None:
    """Tìm và parse dict JSON từ chuỗi văn bản thô của LLM một cách linh hoạt."""
    cleaned = strip_thinking_tags(raw_text)
    if not cleaned:
        return None

    # 1. Thử parse trực tiếp nếu toàn bộ chuỗi đã là JSON
    try:
        loaded = json.loads(cleaned)
        if isinstance(loaded, dict):
            return loaded
    except json.JSONDecodeError:
        pass

    # 2. Thử tìm trong khối markdown ```json ... ```
    for match in _FENCED_JSON_RE.finditer(cleaned):
        candidate = match.group(1).strip()
        try:
            loaded = json.loads(candidate)
            if isinstance(loaded, dict):
                return loaded
        except json.JSONDecodeError:
            continue

    # 3. Quét tìm JSON object hợp lệ từ các vị trí dấu '{' bằng JSONDecoder.raw_decode
    decoder = json.JSONDecoder()
    search_start = 0
    best_dict: dict[str, Any] | None = None

    while True:
        brace_idx = cleaned.find("{", search_start)
        if brace_idx == -1:
            break
        try:
            obj, end_idx = decoder.raw_decode(cleaned, brace_idx)
            if isinstance(obj, dict):
                if "final_answer" in obj:
                    return obj
                if best_dict is None:
                    best_dict = obj
            search_start = end_idx
        except json.JSONDecodeError:
            search_start = brace_idx + 1

    # 4. Thử cắt từ '{' đầu tiên đến '}' cuối cùng
    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        try:
            loaded = json.loads(cleaned[first_brace : last_brace + 1])
            if isinstance(loaded, dict):
                return loaded
        except json.JSONDecodeError:
            pass

    return best_dict


def _build_memory_lookup(
    working_memory: dict[str, ChunkMemoryItem],
) -> dict[str, ChunkMemoryItem]:
    """Chuẩn hóa bảng tra cứu `chunk_id -> ChunkMemoryItem` (không phân biệt hoa/thường)."""
    lookup: dict[str, ChunkMemoryItem] = {}
    for key, item in working_memory.items():
        if key:
            lookup[str(key).strip().lower()] = item
        if item.chunk_id:
            lookup[str(item.chunk_id).strip().lower()] = item
    return lookup


def _normalize_confidence(score: float | None) -> float | None:
    """Giới hạn điểm tự tin trong khoảng [0.0, 1.0]."""
    if score is None:
        return None
    try:
        val = float(score)
    except (TypeError, ValueError):
        return None
    return max(0.0, min(1.0, val))


def _filter_and_ground_evidences(
    raw_evidences: list[EvidenceItemSchema],
    memory_lookup: dict[str, ChunkMemoryItem],
) -> tuple[list[ParsedEvidence], list[str]]:
    """Đối chiếu từng trích dẫn với `working_memory` và lọc bỏ mọi `chunk_id` bịa đặt."""
    grounded_evidences: list[ParsedEvidence] = []
    dropped_ids: list[str] = []

    for ev in raw_evidences:
        extracted_content = (ev.extracted_content or "").strip()
        if not extracted_content:
            continue

        valid_citations: list[ParsedCitation] = []
        seen_chunk_ids: set[uuid.UUID] = set()

        for cit in ev.citations:
            raw_cid = (cit.chunk_id or "").strip()
            if not raw_cid:
                dropped_ids.append(raw_cid)
                continue

            normalized_key = raw_cid.lower()
            try:
                parsed_uuid = uuid.UUID(raw_cid)
                normalized_key = str(parsed_uuid).lower()
            except ValueError:
                pass

            mem_item = memory_lookup.get(normalized_key)
            if mem_item is None:
                # Guardrail: chunk_id không nằm trong working_memory -> loại bỏ!
                dropped_ids.append(raw_cid)
                continue

            if mem_item.chunk_id in seen_chunk_ids:
                continue
            seen_chunk_ids.add(mem_item.chunk_id)

            snippet = (cit.quote_snippet or "").strip()
            if not snippet:
                snippet = mem_item.quote

            valid_citations.append(
                ParsedCitation(
                    chunk_id=mem_item.chunk_id,
                    quote_snippet=snippet,
                )
            )

        # Chỉ giữ lại Evidence nếu có ít nhất 1 Citation hợp lệ trong working_memory
        if valid_citations:
            reasoning = (ev.reasoning_notes or "").strip() or None
            grounded_evidences.append(
                ParsedEvidence(
                    extracted_content=extracted_content,
                    reasoning_notes=reasoning,
                    confidence_score=_normalize_confidence(ev.confidence_score),
                    citations=valid_citations,
                )
            )

    return grounded_evidences, dropped_ids


def _build_fallback_evidences_from_answer(
    final_answer: str,
    working_memory: dict[str, ChunkMemoryItem],
) -> list[ParsedEvidence]:
    """Tạo `ParsedEvidence` dự phòng từ các chunk trong `working_memory` được trích dẫn trong `final_answer`.

    Chỉ kích hoạt khi LLM quên điền mảng `evidences` (hoặc trả về văn bản thuần) nhưng trong câu trả lời
    đã trích dẫn tên tài liệu (`doc_title`) hoặc `chunk_id` có thật trong `working_memory`.
    """
    if not final_answer or not working_memory:
        return []

    answer_lower = final_answer.lower()
    matched_items: list[ChunkMemoryItem] = []
    seen_chunks: set[uuid.UUID] = set()

    for item in working_memory.values():
        if item.chunk_id in seen_chunks:
            continue
        title_lower = (item.doc_title or "").strip().lower()
        cid_lower = str(item.chunk_id).lower()
        if (title_lower and title_lower in answer_lower) or (cid_lower in answer_lower):
            matched_items.append(item)
            seen_chunks.add(item.chunk_id)

    if not matched_items:
        return []

    citations = [
        ParsedCitation(chunk_id=item.chunk_id, quote_snippet=item.quote)
        for item in matched_items
    ]
    return [
        ParsedEvidence(
            extracted_content="Bằng chứng trích xuất từ tài liệu đối chiếu trong phiên điều tra.",
            reasoning_notes="Tự động liên kết từ working_memory dựa trên tài liệu được trích dẫn trong câu trả lời.",
            confidence_score=0.8,
            citations=citations,
        )
    ]


def _detect_insufficient_evidence(text: str) -> bool:
    """Nhận diện nhanh cờ thiếu bằng chứng khi fallback văn bản thuần."""
    lowered = text.lower()
    return any(hint in lowered for hint in _INSUFFICIENT_HINTS)


def parse_agent_final_output(
    raw_text: str,
    working_memory: dict[str, ChunkMemoryItem] | None = None,
) -> ParsedAgentOutput:
    """Phân tích phản hồi cuối cùng của Agent và thực thi Guardrail chống bịa nguồn trích dẫn.

    Args:
        raw_text: Chuỗi phản hồi thô từ LLM ở bước kết luận cuối cùng.
        working_memory: Tập các `ChunkMemoryItem` thu thập được từ `search_documents` trong phiên.

    Returns:
        `ParsedAgentOutput` chứa `final_answer` sạch, cờ `insufficient_evidence`,
        danh sách `evidences` đã đối chiếu `working_memory`, và cờ `is_valid_json`.
    """
    memory = working_memory or {}
    memory_lookup = _build_memory_lookup(memory)
    cleaned_text = strip_thinking_tags(raw_text or "")

    extracted_dict = extract_json_object(raw_text or "")
    if extracted_dict is not None:
        try:
            schema = AgentFinalOutputSchema.model_validate(extracted_dict)
            final_answer = strip_thinking_tags(schema.final_answer).strip()
            if not final_answer:
                final_answer = cleaned_text

            grounded_evidences, dropped_ids = _filter_and_ground_evidences(
                schema.evidences, memory_lookup
            )

            # Nếu LLM không khai báo phần tử nào trong evidences nhưng đã trích dẫn tài liệu
            # có trong working_memory vào final_answer, hỗ trợ liên kết dự phòng.
            if (
                not schema.evidences
                and not schema.insufficient_evidence
                and not grounded_evidences
                and memory
            ):
                grounded_evidences = _build_fallback_evidences_from_answer(
                    final_answer, memory
                )

            return ParsedAgentOutput(
                final_answer=final_answer,
                insufficient_evidence=bool(schema.insufficient_evidence),
                evidences=grounded_evidences,
                is_valid_json=True,
                dropped_citation_ids=dropped_ids,
            )
        except ValidationError:
            pass

    # Fallback an toàn khi LLM không trả về đúng JSON schema
    fallback_answer = cleaned_text
    insufficient = _detect_insufficient_evidence(fallback_answer)
    fallback_evidences: list[ParsedEvidence] = []
    if not insufficient and memory:
        fallback_evidences = _build_fallback_evidences_from_answer(
            fallback_answer, memory
        )

    return ParsedAgentOutput(
        final_answer=fallback_answer,
        insufficient_evidence=insufficient,
        evidences=fallback_evidences,
        is_valid_json=False,
        dropped_citation_ids=[],
    )
