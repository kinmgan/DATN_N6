"""Bộ phân tích đầu ra (Output Parser) & Guardrail chống bịa đặt trích dẫn đa hình cho ReAct Agent Phase 1.

Nhiệm vụ chính:
1. Bóc tách linh hoạt JSON kết luận cuối cùng từ phản hồi của LLM (xử lý thẻ `<think>...</think>` của Qwen3,
   khối markdown ```json ... ```, hoặc văn bản thừa bao quanh JSON).
2. Kiểm tra Guardrail (Strict Polymorphic Citation Grounding):
   - Hỗ trợ đồng thời 2 nguồn bằng chứng của bảng `citation_references` theo quy tắc XOR
     (`CHECK (num_nonnulls(document_chunk_id, external_query_record_id) = 1)`):
     + Nguồn tài liệu (`chunk_id`): đối chiếu với `state.working_memory` (`ChunkMemoryItem`).
     + Nguồn hệ thống ngoài (`record_id` / `external_query_record_id`): đối chiếu với `state.external_records`
       (`ExternalRecordMemoryItem`), hỗ trợ phân giải theo UUID hoặc alias mã hệ thống (`CIC`, `T24`) và
       cross-check khi LLM lỡ điền `record_id` vào ô `chunk_id`.
   - Tự động loại bỏ mọi `citation` không tồn tại trong bộ nhớ phiên (chống hallucination tuyệt đối).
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

from app.modules.investigation.agent.citation_reconcile import reconcile_citations
from app.modules.investigation.agent.quote_utils import repair_quote_snippet
from app.modules.investigation.agent.state import (
    ChunkMemoryItem,
    ExternalRecordMemoryItem,
    FieldSpec,
    ParsedCitation,
    ParsedEvidence,
    ParsedFieldValue,
)

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", flags=re.DOTALL | re.IGNORECASE)
_UNCLOSED_THINK_RE = re.compile(r"^\s*<think>.*$", flags=re.DOTALL | re.IGNORECASE)
_FENCED_JSON_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", flags=re.DOTALL | re.IGNORECASE)
# Lệnh gọi tool viết thành chữ (định dạng gốc của Gemma `<|tool_call>call:x{...}<tool_call|>`, hoặc
# `<tool_call>...</tool_call>`) khi nhà cung cấp không tách được thành `tool_calls`: không bao giờ là câu trả lời.
_TOOL_CALL_BLOCK_RE = re.compile(
    r"<\|?tool_call\|?>.*?(?:<\|?/?tool_call\|?>|$)", flags=re.DOTALL | re.IGNORECASE
)
_BARE_TOOL_CALL_RE = re.compile(r"^\s*call:[A-Za-z_]\w*\s*\{[^\n]*$", flags=re.MULTILINE)

_UUID_PATTERN = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
_ID_KEY_PATTERN = r"(?:record_id|chunk_id|external_query_record_id|document_chunk_id)"
_WRAPPED_RAW_CITATION_ID_RE = re.compile(
    rf"[\(\[]\s*(?:`?{_ID_KEY_PATTERN}`?\s*[:=]\s*`?{_UUID_PATTERN}`?\s*[,;]*\s*)+[\)\]]",
    flags=re.IGNORECASE,
)
_INLINE_RAW_CITATION_ID_RE = re.compile(
    rf"[,;]?\s*`?{_ID_KEY_PATTERN}`?\s*[:=]\s*`?({_UUID_PATTERN})`?",
    flags=re.IGNORECASE,
)
_GROUPED_NUMERIC_CITATION_RE = re.compile(r"\[\s*(\d+(?:\s*[,;]\s*\d+)+)\s*\]")
_UUID_EXTRACT_RE = re.compile(_UUID_PATTERN, flags=re.IGNORECASE)

# Lỗi JSON hay gặp: model chép trường của bản ghi CIC/T24 vào `quote_snippet` mà không escape dấu ngoặc kép
_QUOTE_SNIPPET_VALUE_RE = re.compile(
    r'("quote_snippet"\s*:[ \t]*)([^\n]*?)'
    # `}` chỉ tính là đóng object khi sau nó là object kế, hết mảng hoặc hết dòng (snippet có thể chứa `{}` LaTeX)
    r'(?=[ \t]*(?:\}[ \t]*(?:,[ \t]*(?:\{|$)|\]|$)|,[ \t]*"(?:chunk_id|record_id|external_query_record_id)"\s*:|$))',
    flags=re.MULTILINE,
)
_RECORD_FIELD_RE = re.compile(r'^"\w+"\s*:')
_FINAL_ANSWER_KEY_RE = re.compile(r'"final_answer"\s*:\s*"')
_AFTER_FINAL_ANSWER_RE = re.compile(r'"\s*,\s*"(?:insufficient_evidence|evidences|fields)"\s*:')
_UNREADABLE_ANSWER = (
    "Hệ thống chưa đọc được câu trả lời do mô hình trả về sai định dạng. Vui lòng gửi lại câu hỏi."
)

_INSUFFICIENT_HINTS = (
    "hồ sơ hiện tại không có thông tin",
    "không tìm thấy thông tin trong hồ sơ",
    "chưa có tài liệu",
    "không đủ bằng chứng",
    "không có dữ liệu trong hồ sơ",
)


class CitationItemSchema(BaseModel):
    """Schema Pydantic cho 1 trích dẫn đa hình do LLM sinh ra (`chunk_id` hoặc `record_id`)."""

    chunk_id: str | None = None
    record_id: str | None = None
    external_query_record_id: str | None = None
    quote_snippet: str = ""


class EvidenceItemSchema(BaseModel):
    """Schema Pydantic cho 1 bằng chứng do LLM sinh ra."""

    extracted_content: str
    reasoning_notes: str | None = None
    confidence_score: float | None = None
    citations: list[CitationItemSchema] = Field(default_factory=list)


class FieldItemSchema(BaseModel):
    """Một ô do LLM trả về trong `fields`. Kiểu lỏng: LLM hay ghi số thay vì chuỗi, không để lỗi kiểu làm hỏng cả JSON."""

    code: str = ""
    period: str | int | None = None
    row: int | str | None = None
    value: bool | str | int | float | None = None
    citations: list[CitationItemSchema] = Field(default_factory=list)


class AgentFinalOutputSchema(BaseModel):
    """Schema Pydantic cho JSON kết luận cuối cùng của Agent."""

    final_answer: str
    insufficient_evidence: bool = False
    evidences: list[EvidenceItemSchema] = Field(default_factory=list)
    # Từng phần tử được validate riêng bằng FieldItemSchema, một ô sai không làm hỏng cả lượt
    fields: list[Any] = Field(default_factory=list)


@dataclass(slots=True)
class ParsedAgentOutput:
    """Kết quả đầu ra sau khi qua Output Parser & Guardrail."""

    final_answer: str
    insufficient_evidence: bool = False
    evidences: list[ParsedEvidence] = field(default_factory=list)
    is_valid_json: bool = False
    dropped_citation_ids: list[str] = field(default_factory=list)
    fields: list[ParsedFieldValue] = field(default_factory=list)
    # True khi đang sinh section (allowed_fields khác None) mà JSON thiếu `fields` hoặc hỏng
    fields_invalid: bool = False


_PERIOD_RE = re.compile(r"^\d{4}(-6T|-Q[1-4])?$")


def _select_field_items(
    raw_items: list[Any],
    allowed_fields: list[FieldSpec],
) -> list[tuple[FieldItemSchema, FieldSpec, str | None, int | None]]:
    """Lọc các ô hợp lệ: đúng mã trong `allowed_fields`, kỳ đúng định dạng, có dòng nếu là LIST.

    Ô trùng (cùng mã, kỳ, dòng) chỉ giữ lần đầu. Ô bị loại được bỏ im lặng (không đoán lại từ văn bản).
    """
    specs = {spec.code.strip().lower(): spec for spec in allowed_fields}
    selected: list[tuple[FieldItemSchema, FieldSpec, str | None, int | None]] = []
    seen: set[tuple[str, str | None, int | None]] = set()

    for raw in raw_items:
        try:
            item = FieldItemSchema.model_validate(raw)
        except ValidationError:
            continue

        spec = specs.get(item.code.strip().lower())
        if spec is None:
            continue

        period = None if item.period is None else str(item.period).strip() or None
        row: int | None = None
        if item.row is not None and str(item.row).strip() != "":
            try:
                row = int(str(item.row).strip())
            except ValueError:
                row = None

        if spec.layout == "SINGLE":
            period, row = None, None
        elif spec.layout == "PERIOD":
            if period is None or not _PERIOD_RE.match(period):
                continue
            row = None
        elif spec.layout == "LIST":
            if row is None or row < 0:
                continue
            if period is not None and not _PERIOD_RE.match(period):
                continue
        else:
            continue

        key = (spec.code, period, row)
        if key in seen:
            continue
        seen.add(key)
        selected.append((item, spec, period, row))

    return selected


def _ground_field_values(
    selected: list[tuple[FieldItemSchema, FieldSpec, str | None, int | None]],
    chunk_lookup: dict[str, ChunkMemoryItem],
    record_lookup: dict[str, ExternalRecordMemoryItem],
) -> list[ParsedFieldValue]:
    """Mỗi ô thành một `ParsedEvidence` (qua đúng `_filter_and_ground_evidences`).

    Ô không có trích dẫn hợp lệ vẫn được giữ, `evidence` = None. Snippet gốc của LLM được giữ
    cạnh bản đã sửa để chuẩn hóa/kiểm khớp ở bước sau.
    """
    values: list[ParsedFieldValue] = []
    for item, spec, period, row in selected:
        if item.value is None:
            raw_value = ""
        elif isinstance(item.value, bool):
            raw_value = "true" if item.value else "false"
        else:
            raw_value = str(item.value).strip()
        location = spec.name
        if row is not None:
            location += f" (dòng {row})"
        if period is not None:
            location += f" {period}"
        evidence_schema = EvidenceItemSchema(
            extracted_content=f"{location}: {raw_value}",
            citations=item.citations,
        )
        grounded, _dropped = _filter_and_ground_evidences(
            [evidence_schema], chunk_lookup, record_lookup
        )
        values.append(
            ParsedFieldValue(
                code=spec.code,
                period=period,
                row=row,
                raw_value=raw_value,
                evidence=grounded[0] if grounded else None,
                raw_snippets=[(c.quote_snippet or "").strip() for c in item.citations],
            )
        )
    return values


def strip_thinking_tags(raw_text: str) -> str:
    """Loại bỏ các khối `<think>...</think>` khỏi văn bản phản hồi của mô hình."""
    if not raw_text:
        return ""
    cleaned = _THINK_BLOCK_RE.sub("", raw_text)
    if "<think>" in cleaned.lower() and "</think>" not in cleaned.lower():
        cleaned = _UNCLOSED_THINK_RE.sub("", cleaned)
    return cleaned.strip()


def contains_tool_call_markup(raw_text: str | None) -> bool:
    """Phản hồi có lệnh gọi tool dạng văn bản (không được nhà cung cấp tách thành `tool_calls`)."""
    if not raw_text:
        return False
    return bool(_TOOL_CALL_BLOCK_RE.search(raw_text) or _BARE_TOOL_CALL_RE.search(raw_text))


def strip_tool_call_markup(raw_text: str) -> str:
    """Bỏ các lệnh gọi tool dạng văn bản khỏi phản hồi."""
    if not raw_text:
        return ""
    cleaned = _TOOL_CALL_BLOCK_RE.sub("", raw_text)
    return _BARE_TOOL_CALL_RE.sub("", cleaned).strip()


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


def _escape_quote_snippets(text: str) -> str:
    """Escape lại giá trị `quote_snippet` chứa dấu ngoặc kép trần; giá trị đã hợp lệ giữ nguyên."""

    def _fix(match: re.Match[str]) -> str:
        raw = match.group(2).rstrip()
        tail = "," if raw.endswith(",") else ""
        raw = raw.removesuffix(",").rstrip()
        try:
            if isinstance(json.loads(raw), str):
                return match.group(0)
        except json.JSONDecodeError:
            pass
        is_quoted = len(raw) > 1 and raw.startswith('"') and raw.endswith('"')
        if is_quoted and not _RECORD_FIELD_RE.match(raw):
            raw = raw[1:-1]
        return match.group(1) + json.dumps(raw, ensure_ascii=False) + tail

    return _QUOTE_SNIPPET_VALUE_RE.sub(_fix, text)


def _salvage_final_answer(text: str) -> str | None:
    """Lấy riêng chuỗi `final_answer` khi cả khối JSON hỏng, để JSON thô không lọt ra màn hình.

    Trả `None` nếu văn bản không phải JSON kết luận của agent.
    """
    if not text.startswith(("{", "```")):
        return None
    key = _FINAL_ANSWER_KEY_RE.search(text)
    if key is None:
        return None
    start = key.end() - 1
    try:
        value, end = json.JSONDecoder(strict=False).raw_decode(text, start)
        if text[end:].lstrip()[:1] in ("", ",", "}", "`"):
            return str(value).strip() or _UNREADABLE_ANSWER
    except json.JSONDecodeError:
        pass
    # Chính `final_answer` hỏng (ngoặc kép trần hoặc bị cắt giữa chừng): cắt đến khóa kế tiếp
    boundary = _AFTER_FINAL_ANSWER_RE.search(text, start + 1)
    body = text[start + 1 : boundary.start() if boundary else len(text)]
    body = body.replace("\\n", "\n").replace('\\"', '"').strip()
    return body or _UNREADABLE_ANSWER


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


def _build_external_record_lookup(
    external_records: dict[str, ExternalRecordMemoryItem],
) -> dict[str, ExternalRecordMemoryItem]:
    """Chuẩn hóa bảng tra cứu `record_id -> ExternalRecordMemoryItem` (không phân biệt hoa/thường).

    Đồng thời hỗ trợ ánh xạ dự phòng theo mã hệ thống (`"cic"`, `"t24"`) hoặc `lookup_key`
    nếu trong phiên chỉ có 1 bản ghi của hệ thống đó (ví dụ LLM ghi `"record_id": "CIC"`).
    """
    lookup: dict[str, ExternalRecordMemoryItem] = {}
    by_system: dict[str, list[ExternalRecordMemoryItem]] = {}
    by_lookup_key: dict[str, list[ExternalRecordMemoryItem]] = {}

    for key, item in external_records.items():
        if key:
            lookup[str(key).strip().lower()] = item
        if item.record_id:
            lookup[str(item.record_id).strip().lower()] = item

        sys_code = (item.system_code or "").strip().lower()
        if sys_code:
            by_system.setdefault(sys_code, []).append(item)

        lkey = (item.lookup_key or "").strip().lower()
        if lkey:
            by_lookup_key.setdefault(lkey, []).append(item)

    for sys_code, items in by_system.items():
        if len(items) == 1 and sys_code not in lookup:
            lookup[sys_code] = items[0]

    for lkey, items in by_lookup_key.items():
        if len(items) == 1 and lkey not in lookup:
            lookup[lkey] = items[0]

    return lookup


def _normalize_lookup_key(raw_id: str) -> str:
    """Chuẩn hóa chuỗi ID (UUID hoặc mã hệ thống) về chữ thường để tra cứu."""
    cleaned = raw_id.strip()
    if not cleaned:
        return ""
    try:
        return str(uuid.UUID(cleaned)).lower()
    except ValueError:
        return cleaned.lower()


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
    chunk_lookup: dict[str, ChunkMemoryItem],
    record_lookup: dict[str, ExternalRecordMemoryItem] | None = None,
) -> tuple[list[ParsedEvidence], list[str]]:
    """Đối chiếu từng trích dẫn với `working_memory` và `external_records`, lọc bỏ mọi ID bịa đặt."""
    ext_lookup = record_lookup or {}
    grounded_evidences: list[ParsedEvidence] = []
    dropped_ids: list[str] = []

    for ev in raw_evidences:
        extracted_content = (ev.extracted_content or "").strip()
        if not extracted_content:
            continue

        valid_citations: list[ParsedCitation] = []
        seen_chunk_ids: set[uuid.UUID] = set()
        seen_record_ids: set[uuid.UUID] = set()

        for cit in ev.citations:
            raw_rid = (cit.record_id or cit.external_query_record_id or "").strip()
            raw_cid = (cit.chunk_id or "").strip()
            snippet = (cit.quote_snippet or "").strip()

            if not raw_rid and not raw_cid:
                dropped_ids.append("")
                continue

            # Ưu tiên 1: Tra cứu record_id / external_query_record_id trong record_lookup
            if raw_rid:
                norm_rid = _normalize_lookup_key(raw_rid)
                ext_item = ext_lookup.get(norm_rid)
                if ext_item is not None:
                    if ext_item.record_id not in seen_record_ids:
                        seen_record_ids.add(ext_item.record_id)
                        valid_citations.append(
                            ParsedCitation(
                                chunk_id=None,
                                external_query_record_id=ext_item.record_id,
                                quote_snippet=snippet or ext_item.summary_quote,
                            )
                        )
                    continue

                # Cross-check: nếu LLM đặt nhầm chunk_id vào ô record_id và không truyền chunk_id
                if not raw_cid:
                    mem_cross = chunk_lookup.get(norm_rid)
                    if mem_cross is not None:
                        if mem_cross.chunk_id not in seen_chunk_ids:
                            seen_chunk_ids.add(mem_cross.chunk_id)
                            valid_citations.append(
                                ParsedCitation(
                                    chunk_id=mem_cross.chunk_id,
                                    external_query_record_id=None,
                                    quote_snippet=repair_quote_snippet(snippet, mem_cross.quote)
                                    or mem_cross.quote,
                                )
                            )
                        continue
                    dropped_ids.append(raw_rid)
                    continue
                else:
                    dropped_ids.append(raw_rid)

            # Ưu tiên 2: Tra cứu chunk_id trong chunk_lookup
            if raw_cid:
                norm_cid = _normalize_lookup_key(raw_cid)
                mem_item = chunk_lookup.get(norm_cid)
                if mem_item is not None:
                    if mem_item.chunk_id not in seen_chunk_ids:
                        seen_chunk_ids.add(mem_item.chunk_id)
                        valid_citations.append(
                            ParsedCitation(
                                chunk_id=mem_item.chunk_id,
                                external_query_record_id=None,
                                quote_snippet=repair_quote_snippet(snippet, mem_item.quote)
                                or mem_item.quote,
                            )
                        )
                    continue

                # Ưu tiên 3: Cross-check khi LLM đặt nhầm record_id vào ô chunk_id
                ext_cross = ext_lookup.get(norm_cid)
                if ext_cross is not None:
                    if ext_cross.record_id not in seen_record_ids:
                        seen_record_ids.add(ext_cross.record_id)
                        valid_citations.append(
                            ParsedCitation(
                                chunk_id=None,
                                external_query_record_id=ext_cross.record_id,
                                quote_snippet=snippet or ext_cross.summary_quote,
                            )
                        )
                    continue

                # Guardrail: không khớp bất kỳ nguồn nào trong bộ nhớ phiên -> loại bỏ!
                dropped_ids.append(raw_cid)

        # Chỉ giữ lại Evidence nếu có ít nhất 1 Citation hợp lệ trong working_memory hoặc external_records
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


_EVIDENCE_START_RE = re.compile(r'(?=\{\s*"extracted_content")')
_EXTRACTED_CONTENT_RE = re.compile(r'"extracted_content"\s*:\s*"((?:[^"\\]|\\.)*)"', flags=re.DOTALL)
_SALVAGE_CITATION_ID_RE = re.compile(rf'"({_ID_KEY_PATTERN})"\s*:\s*"({_UUID_PATTERN})"')
_SALVAGE_QUOTE_RE = re.compile(r'"quote_snippet"\s*:\s*"((?:[^"\\]|\\.)*)"', flags=re.DOTALL)


def _json_unescape(raw: str) -> str:
    try:
        return str(json.loads(f'"{raw}"'))
    except json.JSONDecodeError:
        return raw.replace('\\"', '"').replace("\\n", "\n")


def _salvage_evidences(text: str) -> list[EvidenceItemSchema]:
    """Nhặt từng bằng chứng khi khối JSON kết luận hỏng cú pháp ở một chỗ (vd thiếu `":` sau một khóa).

    Chỉ lấy `chunk_id`/`record_id` dạng UUID; mọi trích dẫn vẫn phải qua `_filter_and_ground_evidences`
    (phải có trong bộ nhớ phiên), nên không mở đường cho trích dẫn bịa. Trích đoạn hỏng thì để trống để
    bước đối chiếu lấy lại đoạn trích từ bộ nhớ.
    """
    start = text.find('"evidences"')
    if start < 0:
        return []
    out: list[EvidenceItemSchema] = []
    for segment in _EVIDENCE_START_RE.split(text[start:])[1:]:
        content_match = _EXTRACTED_CONTENT_RE.search(segment)
        id_matches = list(_SALVAGE_CITATION_ID_RE.finditer(segment))
        if content_match is None or not id_matches:
            continue
        citations: list[CitationItemSchema] = []
        for idx, m in enumerate(id_matches):
            window_end = id_matches[idx + 1].start() if idx + 1 < len(id_matches) else len(segment)
            quote_match = _SALVAGE_QUOTE_RE.search(segment, m.end(), window_end)
            snippet = _json_unescape(quote_match.group(1)) if quote_match else ""
            key = "chunk_id" if m.group(1) in ("chunk_id", "document_chunk_id") else "record_id"
            citations.append(CitationItemSchema(**{key: m.group(2), "quote_snippet": snippet}))
        out.append(
            EvidenceItemSchema(extracted_content=_json_unescape(content_match.group(1)), citations=citations)
        )
    return out


def _build_fallback_evidences_from_answer(
    final_answer: str,
    working_memory: dict[str, ChunkMemoryItem],
    external_records: dict[str, ExternalRecordMemoryItem] | None = None,
) -> list[ParsedEvidence]:
    """Tạo `ParsedEvidence` dự phòng từ `working_memory` và `external_records` được nhắc trong `final_answer`.

    Chỉ kích hoạt khi LLM quên điền mảng `evidences` (hoặc trả về văn bản thuần) nhưng trong câu trả lời
    đã trích dẫn tên tài liệu (`doc_title`), `chunk_id`, hoặc hệ thống ngoài (`CIC`, `T24`, `lookup_key`, `record_id`).
    """
    ext_records = external_records or {}
    if not final_answer or (not working_memory and not ext_records):
        return []

    answer_lower = final_answer.lower()
    citations: list[ParsedCitation] = []
    seen_chunks: set[uuid.UUID] = set()
    seen_records: set[uuid.UUID] = set()

    for item in working_memory.values():
        if item.chunk_id in seen_chunks:
            continue
        title_lower = (item.doc_title or "").strip().lower()
        cid_lower = str(item.chunk_id).lower()
        if (title_lower and title_lower in answer_lower) or (cid_lower in answer_lower):
            seen_chunks.add(item.chunk_id)
            citations.append(
                ParsedCitation(
                    chunk_id=item.chunk_id,
                    external_query_record_id=None,
                    quote_snippet=item.quote,
                )
            )

    for ext_item in ext_records.values():
        if ext_item.record_id in seen_records:
            continue
        sys_lower = (ext_item.system_code or "").strip().lower()
        key_lower = (ext_item.lookup_key or "").strip().lower()
        rid_lower = str(ext_item.record_id).lower()
        if (
            (sys_lower and sys_lower in answer_lower)
            or (key_lower and key_lower in answer_lower)
            or (rid_lower in answer_lower)
        ):
            seen_records.add(ext_item.record_id)
            citations.append(
                ParsedCitation(
                    chunk_id=None,
                    external_query_record_id=ext_item.record_id,
                    quote_snippet=ext_item.summary_quote,
                )
            )

    if not citations:
        return []

    return [
        ParsedEvidence(
            extracted_content="Bằng chứng trích xuất từ tài liệu và hệ thống đối chiếu trong phiên điều tra.",
            reasoning_notes="Tự động liên kết từ bộ nhớ phiên dựa trên nguồn dữ liệu được trích dẫn trong câu trả lời.",
            confidence_score=0.8,
            citations=citations,
        )
    ]


def _detect_insufficient_evidence(text: str) -> bool:
    """Nhận diện nhanh cờ thiếu bằng chứng khi fallback văn bản thuần."""
    lowered = text.lower()
    return any(hint in lowered for hint in _INSUFFICIENT_HINTS)


def build_numbered_sources(evidences: list[ParsedEvidence]) -> dict[int, tuple[str, str]]:
    """Đánh số thứ tự [1], [2], ... cho từng nguồn duy nhất, khớp đúng `buildNumberedCitations` ở Frontend.

    Trả về `{số thứ tự: (loại nguồn, uuid thường)}` với loại nguồn `"D"` (chunk tài liệu) hoặc `"E"` (CIC/T24).
    Đây là nguồn sự thật duy nhất cho việc đánh số; `verifier.py` dùng lại hàm này.
    """
    seen_keys: dict[str, int] = {}
    numbered: dict[int, tuple[str, str]] = {}
    for ev in evidences:
        for cit in ev.citations:
            if cit.external_query_record_id is not None:
                kind, uid = "E", str(cit.external_query_record_id).lower()
            elif cit.chunk_id is not None:
                kind, uid = "D", str(cit.chunk_id).lower()
            else:
                continue
            key = f"{kind}:{uid}"
            if key not in seen_keys:
                seen_keys[key] = len(seen_keys) + 1
                numbered[seen_keys[key]] = (kind, uid)
    return numbered


def _build_citation_number_map(evidences: list[ParsedEvidence]) -> dict[str, int]:
    """Bảng tra `uuid -> số thứ tự [n]` suy ra từ `build_numbered_sources`."""
    return {uid: number for number, (_kind, uid) in build_numbered_sources(evidences).items()}


def _normalize_inline_citations(
    final_answer: str,
    evidences: list[ParsedEvidence],
) -> str:
    """Chuyển mọi `(record_id: <uuid>)` / `(chunk_id: <uuid>)` và trích dẫn gộp `[1, 3]` sang `[1] [3]`."""
    if not final_answer:
        return final_answer

    id_to_number = _build_citation_number_map(evidences)
    valid_numbers = set(id_to_number.values())

    def _replace_wrapped(match: re.Match[str]) -> str:
        nums: list[int] = []
        for raw_uid in _UUID_EXTRACT_RE.findall(match.group(0)):
            num = id_to_number.get(raw_uid.lower())
            if num is not None and num not in nums:
                nums.append(num)
        return " ".join(f"[{n}]" for n in nums)

    def _replace_inline(match: re.Match[str]) -> str:
        num = id_to_number.get(match.group(1).lower())
        return f" [{num}]" if num is not None else ""

    def _replace_grouped(match: re.Match[str]) -> str:
        nums = [int(part.strip()) for part in re.split(r"[,;]", match.group(1))]
        if not any(n in valid_numbers for n in nums):
            return match.group(0)
        return " ".join(f"[{n}]" for n in dict.fromkeys(nums))

    normalized = _WRAPPED_RAW_CITATION_ID_RE.sub(_replace_wrapped, final_answer)
    normalized = _INLINE_RAW_CITATION_ID_RE.sub(_replace_inline, normalized)
    if valid_numbers:
        normalized = _GROUPED_NUMERIC_CITATION_RE.sub(_replace_grouped, normalized)
    if normalized == final_answer:
        return final_answer

    normalized = re.sub(r"[ \t]+([.,;:!?\)])", r"\1", normalized)
    normalized = re.sub(r"[ \t]{2,}", " ", normalized)
    return normalized.strip()


def parse_agent_final_output(
    raw_text: str,
    working_memory: dict[str, ChunkMemoryItem] | None = None,
    external_records: dict[str, ExternalRecordMemoryItem] | None = None,
    allowed_fields: list[FieldSpec] | None = None,
) -> ParsedAgentOutput:
    """Phân tích phản hồi cuối cùng của Agent và thực thi Guardrail chống bịa nguồn trích dẫn đa hình.

    Args:
        raw_text: Chuỗi phản hồi thô từ LLM ở bước kết luận cuối cùng.
        working_memory: Tập các `ChunkMemoryItem` thu thập được từ `search_documents` trong phiên.
        external_records: Tập các `ExternalRecordMemoryItem` thu thập được từ `query_cic` / `query_t24` trong phiên.
        allowed_fields: Danh sách ô được phép trả về `fields` (chỉ khi sinh section). `None` = chat, bỏ qua `fields`.

    Returns:
        `ParsedAgentOutput` chứa `final_answer` sạch, cờ `insufficient_evidence`,
        danh sách `evidences` đã đối chiếu `working_memory` & `external_records`, và cờ `is_valid_json`.
        Khi có `allowed_fields`: thêm `fields` và `fields_invalid`.
    """
    memory = working_memory or {}
    ext_memory = external_records or {}
    chunk_lookup = _build_memory_lookup(memory)
    record_lookup = _build_external_record_lookup(ext_memory)
    cleaned_text = strip_tool_call_markup(strip_thinking_tags(raw_text or ""))

    extracted_dict = extract_json_object(raw_text or "")
    if extracted_dict is None or "final_answer" not in extracted_dict:
        repaired_dict = extract_json_object(_escape_quote_snippets(cleaned_text))
        if repaired_dict is not None and "final_answer" in repaired_dict:
            extracted_dict = repaired_dict
    if extracted_dict is not None:
        try:
            schema = AgentFinalOutputSchema.model_validate(extracted_dict)
            final_answer = strip_thinking_tags(schema.final_answer).strip()
            if not final_answer:
                final_answer = cleaned_text

            grounded_evidences, dropped_ids = _filter_and_ground_evidences(
                schema.evidences, chunk_lookup, record_lookup
            )

            # Nếu LLM không khai báo phần tử nào trong evidences nhưng đã trích dẫn tài liệu
            # hoặc hệ thống ngoài có trong bộ nhớ vào final_answer, hỗ trợ liên kết dự phòng.
            if (
                not schema.evidences
                and not schema.insufficient_evidence
                and not grounded_evidences
                and (memory or ext_memory)
            ):
                grounded_evidences = _build_fallback_evidences_from_answer(
                    final_answer, memory, ext_memory
                )

            final_answer = _normalize_inline_citations(final_answer, grounded_evidences)
            # Bổ sung nguồn LLM bỏ sót khỏi evidences (số liệu quy định bị gắn nhầm sang tài liệu hồ sơ)
            try:
                final_answer, grounded_evidences, _ = reconcile_citations(
                    final_answer, grounded_evidences, memory
                )
            except Exception:  # noqa: BLE001 - bước phụ trợ không bao giờ làm gãy lượt
                pass

            field_values: list[ParsedFieldValue] = []
            fields_invalid = False
            if allowed_fields is not None:
                if "fields" not in extracted_dict:
                    fields_invalid = True
                else:
                    field_values = _ground_field_values(
                        _select_field_items(schema.fields, allowed_fields),
                        chunk_lookup,
                        record_lookup,
                    )

            return ParsedAgentOutput(
                final_answer=final_answer,
                insufficient_evidence=bool(schema.insufficient_evidence),
                evidences=grounded_evidences,
                is_valid_json=True,
                dropped_citation_ids=dropped_ids,
                fields=field_values,
                fields_invalid=fields_invalid,
            )
        except ValidationError:
            pass

    # Fallback an toàn khi LLM không trả về đúng JSON schema
    salvaged = _salvage_final_answer(cleaned_text)
    fallback_answer = cleaned_text if salvaged is None else salvaged
    if not fallback_answer:
        # Chỉ còn lệnh gọi tool dạng chữ: không để chuỗi rỗng hay cú pháp thô lọt ra màn hình
        fallback_answer = _UNREADABLE_ANSWER
    insufficient = _detect_insufficient_evidence(fallback_answer)
    fallback_evidences: list[ParsedEvidence] = []
    fallback_dropped: list[str] = []
    if not insufficient and (memory or ext_memory):
        if salvaged is not None:
            # JSON kết luận hỏng một chỗ: giữ các bằng chứng đã khai, vẫn đối chiếu với bộ nhớ phiên
            fallback_evidences, fallback_dropped = _filter_and_ground_evidences(
                _salvage_evidences(cleaned_text), chunk_lookup, record_lookup
            )
        if not fallback_evidences:
            fallback_evidences = _build_fallback_evidences_from_answer(
                fallback_answer, memory, ext_memory
            )

    fallback_answer = _normalize_inline_citations(fallback_answer, fallback_evidences)

    return ParsedAgentOutput(
        final_answer=fallback_answer,
        insufficient_evidence=insufficient,
        evidences=fallback_evidences,
        is_valid_json=False,
        dropped_citation_ids=fallback_dropped,
        fields=[],
        fields_invalid=allowed_fields is not None,
    )
