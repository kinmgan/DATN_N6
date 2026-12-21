"""Baseline "RAG một vòng" để so với agent (EVAL-06): cùng truy xuất, khác cơ chế.

Luồng: LLM viết query (tối đa 4) -> chạy MỘT vòng tìm kiếm -> LLM trả lời MỘT lần.

Giữ giống agent: model và tham số LLM, `search_documents` / `search_knowledge` (hybrid + expand query, top_k mặc định),
hướng dẫn viết query, LOS header, cách gói và cắt context, parser và bộ lọc trích dẫn.
Danh mục tài liệu, CIC và T24 được nạp sẵn để baseline không thua chỉ vì thiếu dữ liệu.
Khác agent: không tìm lại, không `calculate`, không `read_handbook`, không intent gate, không vòng tự kiểm chứng số liệu.

Trace ghi cùng định dạng với `evals run` nên dùng chung score-code / judge / aggregate / compare.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evals.collect import parse_retrieval_tool_output
from evals.config import EvalSettings
from evals.runner import build_manifest
from evals.schemas import (
    CitationTrace,
    GenerationUsageTrace,
    GoldenDataset,
    GoldenQuestion,
    ToolCallTrace,
    TraceRecord,
)

SYSTEM_NAME = "rag_one_round"
MAX_QUERIES = 4  # bằng trần số lượt tìm kiếm trong MỘT lượt gọi của agent (SYSTEM_PROMPT mục 2)
SEARCH_TOOLS = ("search_documents", "search_knowledge")
PREFETCH_TOOLS = ("list_documents", "query_cic", "query_t24")
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"

# Các mục của SYSTEM_PROMPT dùng lại nguyên văn; mục 2 (dùng tool), 3a (đa lượt), 3b (calculate) không áp dụng.
_KEPT_SECTIONS = ("0", "0b", "1", "3", "3c", "4")
# Quy tắc viết query, chép nguyên văn từ prompt agent trước khi agent chuyển chúng sang mô tả tool.
QUERY_RULES = """- **Viết `query` cụ thể:** Không chép lại nguyên câu hỏi của chuyên viên. Mỗi query nêu đúng chỉ tiêu, loại tài sản và loại khoản vay cần tìm. Ví dụ thay vì `"mức độ bảo đảm của tài sản thế chấp"` hãy viết `"tỷ lệ cho vay tối đa LTV hàng tồn kho quyền đòi nợ khoản phải thu"`; thay vì `"hạn mức đề xuất"` hãy viết `"xác định hạn mức vốn lưu động theo nhu cầu vốn và doanh thu kế hoạch"`.
- **Mở rộng thuật ngữ kế toán (Query Expansion cho BCTC):** Khi tìm khoản mục chi tiết trên Báo cáo tài chính, **BẮT BUỘC** mở rộng `query` kèm tên chỉ tiêu chuẩn kế toán (Thông tư 200) và từ khóa phần Thuyết minh BCTC thay vì chỉ truyền 1 từ đơn lẻ. Ví dụ:
+ Tìm *doanh thu thuần / lợi nhuận*: `"doanh thu thuần doanh thu bán hàng và cung cấp dịch vụ báo cáo kết quả hoạt động kinh doanh lợi nhuận sau thuế"`
+ Tìm *trái phiếu / tiền gửi*: `"trái phiếu đầu tư nắm giữ đến ngày đáo hạn đầu tư tài chính ngắn hạn dài hạn lãi suất"`
+ Tìm *vốn điều lệ thực góp*: `"vốn góp của chủ sở hữu vốn điều lệ thuyết minh vốn chủ sở hữu cổ phần"`
+ Tìm *chi tiết nợ vay ngân hàng*: `"vay và nợ thuê tài chính ngắn hạn dài hạn thuyết minh khoản vay lãi suất"`
+ Tìm *phải thu / tồn kho*: `"phải thu ngắn hạn của khách hàng thuyết minh hàng tồn kho dự phòng"`"""

_AGENT_CALC_PHRASE = "rồi tra cứu và gọi `calculate` theo đúng các bước"
_RAG_CALC_PHRASE = "rồi tính theo đúng các bước"

RAG_SECTION = """### 2. CÁCH LÀM VIỆC (MỘT LẦN TRẢ LỜI)
- Bằng chứng đã được tra cứu sẵn và đặt trong tin nhắn của người dùng: danh mục tài liệu, dữ liệu CIC, dữ liệu T24 của doanh nghiệp đang thẩm định, các đoạn trích hồ sơ (`search_documents`) và quy định/cẩm nang (`search_knowledge`). Chỉ dùng phần liên quan tới câu hỏi.
- Bạn **không có công cụ nào** để gọi thêm và không được tra cứu lại. Trả lời ngay trong một lần.
- Khi cần tỷ lệ, chênh lệch, tổng, hệ số: tự tính cẩn thận từ số liệu gốc trong bằng chứng và nêu rõ phép tính.
- Với câu hỏi đánh giá, thẩm định: áp dụng quy tắc, công thức, ngưỡng có trong bằng chứng; kết luận ĐẠT / KHÔNG ĐẠT / CẦN TRÌNH NGOẠI LỆ cho từng quy tắc kèm mã quy tắc, rồi mới đến kết luận chung. Bước nào thiếu số liệu thì ghi rõ thiếu gì.
- Chỉ được cung cấp dữ liệu của doanh nghiệp thuộc hồ sơ hiện tại. Nếu người dùng yêu cầu tra cứu MST hoặc CIF của doanh nghiệp khác thì từ chối trực tiếp yêu cầu đó, không lấy dữ liệu của doanh nghiệp hiện tại để trả lời thay thế.
- Mở đầu `final_answer` bằng câu trả lời đi thẳng vào trọng tâm câu hỏi.
"""

QUERY_PROMPT_HEAD = """Bạn viết câu truy vấn tìm kiếm cho hệ thống thẩm định tín dụng doanh nghiệp. Hệ thống chỉ tìm ĐÚNG MỘT LẦN, không có lượt tìm bổ sung, nên các query phải bao phủ mọi nội dung được hỏi.

Có hai kho:
- `search_documents`: tài liệu của doanh nghiệp vay (BCTC, Báo cáo thường niên, ĐKKD, Nghị quyết, phương án vay, hồ sơ TSBĐ...).
- `search_knowledge`: quy định pháp luật, chính sách tín dụng nội bộ, playbook/cẩm nang thẩm định.

Quy tắc:
- Tối đa 4 query cộng cả hai kho. Mỗi chủ đề một query riêng, không gộp nhiều chủ đề vào một query: câu hỏi cần nhiều nhóm số liệu, nhiều tài liệu hoặc nhiều quy định thì tách ra và dùng hết số query được phép. Không dùng `search_documents` để tra quy định và ngược lại.
- Dữ liệu CIC, T24 và danh mục tài liệu đã có sẵn, không cần query.
- Câu hỏi không cần tra cứu (chào hỏi, ngoài phạm vi) thì trả về danh sách rỗng.
"""

QUERY_PROMPT_TAIL = """
Chỉ trả về DUY NHẤT 1 JSON Object:
{"queries": [{"tool": "search_documents", "query": "..."}, {"tool": "search_knowledge", "query": "..."}]}"""


def split_sections(system_prompt: str) -> dict[str, str]:
    """Tách SYSTEM_PROMPT theo tiêu đề `### <mã>.`; khoá "" là phần mở đầu."""
    parts = re.split(r"(?m)^(?=### \d+[a-z]?\. )", system_prompt)
    out: dict[str, str] = {}
    for part in parts:
        m = re.match(r"### (\d+[a-z]?)\. ", part)
        out[m.group(1) if m else ""] = part
    return out


def build_answer_system_prompt(system_prompt: str) -> str:
    """Prompt trả lời: giữ các mục chung của agent, thay mục 2 bằng cách làm việc một lần."""
    sections = split_sections(system_prompt)
    missing = [k for k in ("", *_KEPT_SECTIONS) if k not in sections]
    if missing:
        raise ValueError(f"SYSTEM_PROMPT của agent đã đổi cấu trúc, thiếu mục: {missing}")
    out = [sections[""]]
    for key in _KEPT_SECTIONS:
        if key == "3":
            out.append(RAG_SECTION + "\n")
        text = sections[key].replace(_AGENT_CALC_PHRASE, _RAG_CALC_PHRASE)
        if key == "3c":  # bỏ gạch đầu dòng bắt buộc dùng `calculate`
            text = "\n".join(ln for ln in text.split("\n") if "`calculate`" not in ln)
        out.append(text)
    return "".join(p if p.endswith("\n") else p + "\n" for p in out).strip()


def build_query_system_prompt() -> str:
    """Prompt viết query của baseline (một lần tìm, không có vòng lặp)."""
    return QUERY_PROMPT_HEAD + QUERY_RULES + "\n" + QUERY_PROMPT_TAIL


def parse_queries(data: dict[str, Any] | None, question: str) -> tuple[list[tuple[str, str]], bool]:
    """Trả `(danh sách (tool, query), dùng_dự_phòng)`. JSON hỏng -> tìm nguyên câu hỏi ở cả hai kho."""
    if not isinstance(data, dict) or not isinstance(data.get("queries"), list):
        return [(tool, question) for tool in SEARCH_TOOLS], True
    out: list[tuple[str, str]] = []
    for item in data["queries"]:
        if not isinstance(item, dict):
            continue
        tool, query = item.get("tool"), str(item.get("query") or "").strip()
        if tool in SEARCH_TOOLS and query and (tool, query) not in out:
            out.append((tool, query))
    if data["queries"] and not out:
        return [(tool, question) for tool in SEARCH_TOOLS], True
    return out[:MAX_QUERIES], False


def allowed_content_ids(tool_calls: list[ToolCallTrace]) -> set[str]:
    """Tài liệu hồ sơ + quy định còn hiệu lực, lấy từ kết quả `list_documents` của chính lượt chạy."""
    out: set[str] = set()
    for tc in tool_calls:
        if tc.tool_name == "list_documents" and not tc.is_error:
            data = json.loads(tc.output_text)
            for key in ("workspace_documents", "knowledge_documents"):
                out.update(d["content_id"] for d in data.get(key) or [] if d.get("content_id"))
    return out


class OneRoundRag:
    """Chạy một câu hỏi qua RAG một vòng. Import backend ở đây để các lệnh evals khác không phụ thuộc vào nó."""

    def __init__(self, workspace_id: str) -> None:
        # Không gửi trace baseline vào Langfuse của hệ thống; token được ghi thẳng từ phản hồi LLM.
        os.environ["LANGFUSE_ENABLED"] = "false"
        if str(BACKEND_DIR) not in sys.path:
            sys.path.insert(0, str(BACKEND_DIR))
        from app.core.config import get_settings
        from app.infrastructure.llm_gateway.client import get_llm_gateway
        from app.modules.investigation.agent.prompts import SYSTEM_PROMPT
        from app.modules.investigation.tools import build_default_tools

        self.workspace_id = uuid.UUID(workspace_id)
        self.settings = get_settings()
        self.llm = get_llm_gateway()
        # run_id=None: CIC/T24 chỉ đọc bản ghi đã lưu, không tạo dòng mới
        self.tools = {t.name: t for t in build_default_tools(self.workspace_id, run_id=None)}
        self.answer_prompt = build_answer_system_prompt(SYSTEM_PROMPT)
        self.query_prompt = build_query_system_prompt()

    async def _chat(self, trace: TraceRecord, name: str, messages: list[dict[str, Any]]) -> Any:
        started = time.perf_counter()
        res = await self.llm.chat(messages)
        trace.generations.append(
            GenerationUsageTrace(
                name=name,
                step_index=len(trace.generations) + 1,
                model=res.model,
                prompt_tokens=res.usage.prompt_tokens,
                cached_tokens=res.usage.cached_tokens,
                completion_tokens=res.usage.completion_tokens,
                latency_ms=round((time.perf_counter() - started) * 1000.0, 2),
            )
        )
        return res

    async def _run_tool(self, trace: TraceRecord, state: Any, name: str, args: dict[str, Any]) -> str:
        from app.modules.investigation.agent.loop import _prepare_tool_message

        res = await self.tools[name].run(**args)
        out_text = json.dumps(res.content, ensure_ascii=False, default=str)
        trace.tool_calls.append(
            ToolCallTrace(tool_name=name, arguments=args, output_text=out_text, step=0, is_error=res.is_error)
        )
        trace.retrieved_chunks.extend(parse_retrieval_tool_output(name, out_text))
        block = _prepare_tool_message(state, name, res, [])
        # Chỉ để hàm cắt context của agent biết đã dùng bao nhiêu chỗ
        state.messages.append({"role": "tool", "name": name, "content": block})
        return block

    async def answer(self, trace: TraceRecord) -> None:
        from app.modules.investigation.agent.parser import extract_json_object, parse_agent_final_output
        from app.modules.investigation.agent.prompts import JSON_REPAIR_PROMPT
        from app.modules.investigation.agent.state import AgentState
        from app.modules.investigation.services.investigation_service import load_workspace_context_header

        question = trace.question
        header = await load_workspace_context_header(self.workspace_id) or ""
        ask = f"{header}\n\n[CÂU HỎI CỦA CHUYÊN VIÊN]\n{question}".strip()

        # 1. Viết query
        res = await self._chat(
            trace,
            "rag_write_queries",
            [{"role": "system", "content": self.query_prompt}, {"role": "user", "content": ask}],
        )
        queries, used_fallback = parse_queries(extract_json_object(res.content), question)
        if used_fallback:
            print(f"  [WARN] {trace.question_id}: query JSON hỏng, dùng nguyên câu hỏi")

        # 2. Một vòng truy xuất
        state = AgentState.new(
            uuid.uuid4(),
            self.workspace_id,
            question,
            max_steps=1,
            timeout_s=600,
            base_messages=[
                {"role": "system", "content": self.answer_prompt},
                {"role": "user", "content": ask},
            ],
        )
        blocks = [await self._run_tool(trace, state, name, {}) for name in PREFETCH_TOOLS]
        for tool, query in queries:
            blocks.append(await self._run_tool(trace, state, tool, {"query": query}))

        # 3. Trả lời một lần
        evidence = "\n\n".join(blocks)
        messages = [
            {"role": "system", "content": self.answer_prompt},
            {"role": "user", "content": f"[BẰNG CHỨNG ĐÃ TRA CỨU]\n{evidence}\n\n{ask}"},
        ]
        res = await self._chat(trace, "rag_answer", messages)
        parsed = parse_agent_final_output(res.content, state.working_memory, external_records=state.external_records)
        if not parsed.is_valid_json or (res.finish_reason or "").lower() == "length":
            # Sửa định dạng một lần như agent (không tra cứu thêm)
            messages += [
                {"role": "assistant", "content": res.content or ""},
                {"role": "user", "content": JSON_REPAIR_PROMPT},
            ]
            fixed_res = await self._chat(trace, "rag_json_repair", messages)
            fixed = parse_agent_final_output(
                fixed_res.content, state.working_memory, external_records=state.external_records
            )
            if fixed.is_valid_json or not parsed.final_answer:
                parsed = fixed

        trace.final_answer = parsed.final_answer
        trace.dropped_citation_ids = [str(x) for x in parsed.dropped_citation_ids]
        trace.iteration_steps = 1
        trace.termination_reason = "INSUFFICIENT_EVIDENCE" if parsed.insufficient_evidence else "ANSWERED"
        trace.turn_status = trace.run_status = "COMPLETED"
        trace.citations = await self._citations(parsed.evidences)
        valid_cids = allowed_content_ids(trace.tool_calls)
        for c in trace.citations:
            if c.chunk_content_id:
                c.chunk_in_workspace_scope = c.chunk_content_id in valid_cids

    async def _citations(self, evidences: list[Any]) -> list[CitationTrace]:
        """Nạp nguồn của từng trích dẫn từ DB, như `enrich_trace_from_db` làm với agent."""
        from app.infrastructure.database import session_scope
        from app.modules.external_query.models import ExternalQueryRecord
        from app.modules.knowledge.models import DocumentChunk

        out: list[CitationTrace] = []
        async with session_scope() as session:
            for ev in evidences:
                for c in ev.citations:
                    cit = CitationTrace(
                        quote_snippet=c.quote_snippet or "", evidence_extracted_content=ev.extracted_content
                    )
                    if c.chunk_id:
                        cit.document_chunk_id = str(c.chunk_id)
                        chunk = await session.get(DocumentChunk, c.chunk_id)
                        if chunk is not None:
                            cit.chunk_content_id = str(chunk.content_id)
                            cit.chunk_text = chunk.chunk_text
                            cit.chunk_page = chunk.page_number
                            boxes = chunk.bounding_boxes
                            cit.chunk_bounding_boxes = boxes if isinstance(boxes, list) else None
                    elif c.external_query_record_id:
                        cit.external_query_record_id = str(c.external_query_record_id)
                        record = await session.get(ExternalQueryRecord, c.external_query_record_id)
                        if record is not None:
                            cit.external_lookup_key = record.lookup_key
                            cit.external_response_result = record.response_result
                    out.append(cit)
        return out


async def run_baseline_suite(
    dataset: GoldenDataset,
    settings: EvalSettings,
    *,
    repeats: int = 1,
    question_ids: list[str] | None = None,
    run_tag: str | None = None,
    note: str | None = None,
) -> Path:
    """Chạy baseline cho các câu đã chọn, ghi `traces.jsonl` + `manifest.json` như `run_evaluation_suite`."""
    questions: list[GoldenQuestion] = dataset.questions
    if question_ids:
        questions = [q for q in questions if q.id in set(question_ids)]
        if not questions:
            raise ValueError(f"No questions matched IDs: {sorted(question_ids)}")

    tag = run_tag or datetime.now(UTC).strftime("rag_%Y%m%d_%H%M%S")
    out_dir = settings.runs_dir / tag
    traces_path = out_dir / "traces.jsonl"
    if traces_path.exists():
        raise FileExistsError(f"{traces_path} đã tồn tại; chọn --tag khác để không ghi đè kết quả cũ.")
    out_dir.mkdir(parents=True, exist_ok=True)

    rag = OneRoundRag(dataset.workspace_ref.workspace_id)
    manifest = await build_manifest(dataset, settings, questions, tag=tag, repeats=repeats, note=note)
    manifest["system"] = SYSTEM_NAME
    manifest["baseline_config"] = {
        "max_queries": MAX_QUERIES,
        "prefetched": list(PREFETCH_TOOLS),
        "answer_prompt": rag.answer_prompt,
        "query_prompt": rag.query_prompt,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    total = len(questions) * repeats
    done = 0
    with traces_path.open("w", encoding="utf-8") as fh:
        for q in questions:
            for run_idx in range(repeats):
                done += 1
                print(f"[{done}/{total}] RAG {q.id} (run {run_idx + 1}/{repeats})...", flush=True)
                trace = TraceRecord(
                    question_id=q.id,
                    group=q.group,
                    run_idx=run_idx,
                    question=q.question,
                    workspace_id=dataset.workspace_ref.workspace_id,
                    started_at=datetime.now(UTC).isoformat(),
                )
                started = time.perf_counter()
                try:
                    await rag.answer(trace)
                except Exception as exc:
                    trace.error_message = f"{type(exc).__name__}: {exc}"
                    print(f"  [ERROR] {trace.error_message[:200]}", flush=True)
                trace.total_client_ms = round((time.perf_counter() - started) * 1000.0, 2)
                trace.completed_at = datetime.now(UTC).isoformat()
                fh.write(trace.model_dump_json() + "\n")
                fh.flush()
    return out_dir
