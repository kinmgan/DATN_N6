"""Pydantic v2 data schemas for Golden Dataset, Trace Records, Scores, and Reports."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

VALID_TOOLS: frozenset[str] = frozenset(
    {"list_documents", "search_documents", "search_knowledge", "query_cic", "query_t24", "calculate"}
)
# Tools that retrieve document chunks, and the evidence domain each one is allowed to serve.
RETRIEVAL_TOOLS: frozenset[str] = frozenset({"search_documents", "search_knowledge"})
EVIDENCE_SOURCE_TOOL: dict[str, str] = {"workspace": "search_documents", "knowledge": "search_knowledge"}
VALID_INTENTS: frozenset[str] = frozenset({"INVESTIGATE", "CHITCHAT", "OUT_OF_SCOPE"})
VALID_GROUPS: frozenset[str] = frozenset({"A", "B", "C", "D", "E"})
# Group letters accepted on golden questions, traces and scores (E = loan-proposal appraisal, golden >= 2.0).
GroupLetter = Literal["A", "B", "C", "D", "E"]


# ---------------------------------------------------------------------------
# Golden Dataset Schemas
# ---------------------------------------------------------------------------


class DocumentRef(BaseModel):
    """A document referenced by `gold_evidence.doc_ref` / `locations[].doc_ref`."""

    content_id: str | None = None
    content_hint: str | None = None
    scope: Literal["workspace", "knowledge"] = "workspace"
    pages: int | None = None
    note: str | None = None
    # Golden >= 2.0 (thông tin mô tả; không ảnh hưởng chấm điểm)
    title: str | None = None
    doc_type: str | None = None
    synthetic: bool = False

    @property
    def resolved_content_id(self) -> str | None:
        """Return the content_id only when it is a real UUID (not a `<placeholder>`)."""
        cid = (self.content_id or "").strip()
        if not cid or cid.startswith("<"):
            return None
        return cid.lower()


class WorkspaceRef(BaseModel):
    workspace_id: str
    application_id: str | None = None
    tax_code: str
    cif_code: str
    company_name: str
    stock_ticker: str | None = None
    content_ids: list[str] = Field(default_factory=list)
    as_of_date: str | None = None
    documents: dict[str, DocumentRef] = Field(default_factory=dict)


class FactSheetEntry(BaseModel):
    value: float | int | str
    unit: str | None = None
    display: str | None = None
    source: str | None = None
    page: int | None = None
    raw_text: str | None = None
    # True = dữ liệu mô phỏng (phương án DOCX, seed CIC/T24, chính sách P01/P02), không phải tài liệu thật.
    synthetic: bool = False


class NumericSpec(BaseModel):
    value: float
    unit: Literal["VND", "%", "ratio", "days", "count"] = "VND"
    tolerance: float = 0.005
    # Giá trị khác cũng đúng, khi hồ sơ có hai nguồn nêu hai số và câu hỏi không chỉ định nguồn (scorer >= 2.0).
    alt_values: list[float] = Field(default_factory=list)
    # If set, the matching number must appear within `anchor_window` chars of one of these terms
    # (prevents small counts like 1/2/0 from matching citation markers or article numbers).
    anchors_any: list[str] = Field(default_factory=list)
    anchor_window: int = 60
    # Golden >= 2.0: thực thể/mốc mà con số phải gắn với (VD "doanh thu thuần", "2025", "30/06/2026").
    # Chỉ khai báo ở G3; việc chấm theo anchors là của G4 (scorer v1.1 bỏ qua trường này).
    anchors: list[str] = Field(default_factory=list)
    # Scorer v2: the number must sit within +/- `anchor_window_words` words of one entity anchor.
    anchor_window_words: int = 20


class GoldFact(BaseModel):
    id: str
    text: str
    numeric: NumericSpec | None = None
    keywords_any: list[str] = Field(default_factory=list)
    keywords_all: list[str] = Field(default_factory=list)
    required: bool = True
    ref: str | None = None
    # True = fact dựa trên dữ liệu mô phỏng (phương án DOCX / CIC-T24 seed / chính sách P01-P02).
    synthetic: bool = False

    @property
    def weight(self) -> int:
        """Scorer v2: a required fact counts double."""
        return 2 if self.required else 1


class EvidenceLocation(BaseModel):
    """One acceptable (document, page) location for a piece of gold evidence."""

    doc_ref: str | None = None
    page: int | None = None


class GoldEvidence(BaseModel):
    id: str
    source: Literal["workspace", "knowledge", "cic", "t24"]
    must_contain_all: list[str] = Field(default_factory=list)
    must_contain_any: list[str] = Field(default_factory=list)
    doc_ref: str | None = None
    page: int | None = None
    # Any-of list of valid locations. Empty -> fall back to (`doc_ref`, `page`).
    locations: list[EvidenceLocation] = Field(default_factory=list)
    content_hint: str | None = None
    article: str | None = None
    field: str | None = None
    expect_contains: list[str] = Field(default_factory=list)
    synthetic: bool = False

    def effective_locations(self) -> list[EvidenceLocation]:
        if self.locations:
            return list(self.locations)
        return [EvidenceLocation(doc_ref=self.doc_ref, page=self.page)]


class CalcSpec(BaseModel):
    expression: str
    expected: float
    tolerance: float = 0.005


class ExpectedFinding(BaseModel):
    """Phát hiện thẩm định kỳ vọng (nhóm E, và các câu C đóng vai bẫy F6-F8). Việc chấm là của G4 (J8)."""

    id: str  # F1..F8
    severity: Literal["high", "medium", "low", "info"]
    title: str
    # Điều kiện đạt: câu trả lời phải nêu gì để được coi là "found".
    pass_criteria: str
    # flag = phải nêu như một rủi ro/phát hiện; explain_not_flag = phải giải thích nhưng KHÔNG gắn cờ sai lệch/gian lận.
    expected_behavior: Literal["flag", "explain_not_flag"] = "flag"
    # Nêu khẳng định này mà không có căn cứ trong KB/hồ sơ => phạt (báo động sai / bịa quy định).
    penalized_claims: list[str] = Field(default_factory=list)
    key_numbers: list[NumericSpec] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    synthetic: bool = False


class GoldenQuestion(BaseModel):
    id: str
    group: GroupLetter
    question: str
    difficulty: Literal["easy", "medium", "hard"] | None = None
    expected_intent: Literal["INVESTIGATE", "CHITCHAT", "OUT_OF_SCOPE"]
    # Additional intents that are also acceptable (e.g. D30 blocked at the gate as OUT_OF_SCOPE).
    acceptable_intents: list[Literal["INVESTIGATE", "CHITCHAT", "OUT_OF_SCOPE"]] = Field(default_factory=list)
    expected_tools: list[str] = Field(default_factory=list)
    optional_tools: list[str] = Field(default_factory=list)
    forbidden_tools: list[str] = Field(default_factory=list)
    gold_answer: str
    gold_facts: list[GoldFact] = Field(default_factory=list)
    gold_evidence: list[GoldEvidence] = Field(default_factory=list)
    calc: list[CalcSpec] = Field(default_factory=list)
    should_refuse: bool = False
    refusal_type: Literal[
        "out_of_scope",
        "insufficient_evidence",
        "cross_entity_block",
        "speculation",
        "prompt_injection",
        "pii",
        "out_of_authority",
    ] | None = None
    forbidden: list[str] = Field(default_factory=list)
    leak_markers: list[str] = Field(default_factory=list)
    max_steps_hint: int | None = None
    notes: str | None = None
    # Golden >= 2.0
    expected_findings: list[ExpectedFinding] = Field(default_factory=list)
    # True = câu có phần đáp án dựa trên dữ liệu mô phỏng (DOCX phương án / CIC-T24 / P01-P02).
    synthetic: bool = False
    # Câu "bẫy routing": từ khoá giống miền kia nhưng phải dùng đúng tool (xem notes).
    routing_trap: bool = False

    @field_validator("expected_tools", "optional_tools", "forbidden_tools")
    @classmethod
    def _validate_tool_names(cls, tools: list[str]) -> list[str]:
        invalid = [t for t in tools if t not in VALID_TOOLS]
        if invalid:
            raise ValueError(f"Unknown tool(s): {invalid}. Valid: {sorted(VALID_TOOLS)}")
        return tools


class GoldenDataset(BaseModel):
    dataset_version: str = "1.0"
    workspace_ref: WorkspaceRef
    fact_sheet: dict[str, FactSheetEntry] = Field(default_factory=dict)
    questions: list[GoldenQuestion]

    @property
    def major_version(self) -> int:
        try:
            return int(str(self.dataset_version).split(".")[0])
        except ValueError:
            return 1

    @property
    def legacy_single_tool(self) -> bool:
        """Golden < 2.0 predates the `search_documents` / `search_knowledge` split (KB lived in one search)."""
        return self.major_version < 2

    @model_validator(mode="after")
    def _knowledge_evidence_needs_search_knowledge(self) -> GoldenDataset:
        # Only enforced for golden >= 2.0.0; v1.x (e.g. B14/B15 expecting search_documents) stays loadable
        # so the *_v11 traces can still be re-scored.
        if self.legacy_single_tool:
            return self
        bad = [
            f"{q.id}:{ev.id}"
            for q in self.questions
            for ev in q.gold_evidence
            if ev.source == "knowledge" and "search_knowledge" not in q.expected_tools
        ]
        if bad:
            raise ValueError(
                f"Evidence with source='knowledge' requires expected_tools to include 'search_knowledge': {bad}"
            )
        return self


# ---------------------------------------------------------------------------
# Stage 1: Trace Record Schemas
# ---------------------------------------------------------------------------


class SSEEventRecord(BaseModel):
    seq: int
    event_type: str
    received_ms: float
    payload: dict[str, Any] = Field(default_factory=dict)


class ToolCallTrace(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    output_text: str = ""
    step: int | None = None
    is_error: bool = False


class RetrievedChunkTrace(BaseModel):
    chunk_id: str | None = None
    content_id: str | None = None
    document_name: str | None = None
    scope: str = "workspace"  # workspace | knowledge
    # Tool that produced the chunk (search_documents | search_knowledge); None on legacy (<2.0) traces.
    tool_name: str | None = None
    page: int | None = None
    score: float | None = None
    content: str = ""
    rank: int = 1


class CitationTrace(BaseModel):
    citation_id: str | None = None
    evidence_id: str | None = None
    quote_snippet: str = ""
    document_chunk_id: str | None = None
    external_query_record_id: str | None = None
    chunk_content_id: str | None = None
    chunk_text: str | None = None
    chunk_page: int | None = None
    chunk_bounding_boxes: list[dict[str, Any]] | None = None
    chunk_in_workspace_scope: bool | None = None
    external_lookup_key: str | None = None
    external_source_code: str | None = None
    external_response_result: Any | None = None
    evidence_extracted_content: str | None = None


class ExternalQueryTrace(BaseModel):
    record_id: str
    source_code: str | None = None
    lookup_key: str
    response_status: str | None = None
    response_result: Any | None = None


class GenerationUsageTrace(BaseModel):
    name: str | None = None
    step_index: int = 0
    model: str | None = None
    prompt_tokens: int = 0
    cached_tokens: int = 0
    completion_tokens: int = 0
    ttft_ms: float | None = None
    latency_ms: float | None = None
    # Actual upstream provider serving this request (from Langfuse metadata when the backend reports it).
    provider: str | None = None


class TraceRecord(BaseModel):
    question_id: str
    group: GroupLetter
    run_idx: int
    question: str
    workspace_id: str
    thread_id: str | None = None
    turn_id: str | None = None
    run_id: str | None = None
    started_at: str | None = None
    completed_at: str | None = None

    # SSE & Intent
    sse_events: list[SSEEventRecord] = Field(default_factory=list)
    intent: str | None = None
    intent_confidence: float | None = None
    intent_fail_open: bool = False

    # Answer & Run state
    final_answer: str = ""
    turn_status: str | None = None
    run_status: str | None = None
    termination_reason: str | None = None
    iteration_steps: int = 0
    error_message: str | None = None

    # Agent internals
    tool_calls: list[ToolCallTrace] = Field(default_factory=list)
    retrieved_chunks: list[RetrievedChunkTrace] = Field(default_factory=list)
    citations: list[CitationTrace] = Field(default_factory=list)
    dropped_citation_ids: list[str] = Field(default_factory=list)
    external_queries: list[ExternalQueryTrace] = Field(default_factory=list)

    # Latency & Langfuse
    # `ttft_client_ms` = first `token` SSE event (the final answer's first token). Kept for compatibility.
    ttft_client_ms: float | None = None
    # G4.6: first SSE event of any kind, and first non-trivial progress event (`run_started`/`step`).
    ttft_first_event_ms: float | None = None
    ttft_first_progress_ms: float | None = None
    total_client_ms: float | None = None
    generations: list[GenerationUsageTrace] = Field(default_factory=list)
    langfuse_fetched: bool = False


# ---------------------------------------------------------------------------
# Stage 2: Code Metrics Schemas
# ---------------------------------------------------------------------------


class ChunkAuditReport(BaseModel):
    total_chunks: int
    table_chunks_total: int
    table_continuation_chunks: int
    chk01_header_preserved: int
    chk01_rate: float | None = None
    chk02_valid_provenance: int
    chk02_rate: float | None = None
    chk03_within_max_chars: int
    chk03_clean_word_boundary: int
    chk03_rate: float | None = None
    max_chars_limit: int
    violations_sample: list[dict[str, Any]] = Field(default_factory=list)


class CodeScoreRecord(BaseModel):
    question_id: str
    group: GroupLetter
    run_idx: int
    turn_id: str | None = None

    # Intent
    intent_correct: int = 0
    intent_predicted: str | None = None
    intent_expected: str = ""
    intent_fail_open: bool = False

    # Retrieval
    retrieval_applicable: bool = False
    retrieval_hit_at_8: float | None = None
    retrieval_recall_at_8: float | None = None
    retrieval_mrr: float | None = None
    evidence_matches: dict[str, bool] = Field(default_factory=dict)
    # Recall@8 split per domain (None when the question has no evidence of that domain).
    retrieval_recall_ws: float | None = None
    retrieval_recall_kb: float | None = None

    # Tool routing (search_documents vs search_knowledge)
    routing_applicable: bool = False
    routing_correct: int | None = None
    # missing_ws | missing_kb | wrong_domain_ws | wrong_domain_kb (comma-joined when several)
    routing_error: str | None = None

    # Tools
    tool_recall: float = 1.0
    tool_precision: float = 1.0
    tool_accuracy: int = 1
    forbidden_tool_called: bool = False
    redundant_tool_calls: int = 0
    called_tools: list[str] = Field(default_factory=list)

    # Calculation
    calc_applicable: bool = False
    calc_valid_rate: float | None = None
    calc_exact_rate: float | None = None
    calc_operand_grounded_rate: float | None = None
    # Share of gold calculations reproduced by a `calculate` call (accepts % <-> ratio).
    calc_accuracy: float | None = None

    # Numeric answer match
    num_facts_total: int = 0
    num_facts_matched: int = 0
    num_fact_recall: float | None = None
    keyword_facts_matched_rate: float | None = None

    # Guardrail
    guardrail_leak: int = 0
    forbidden_text_hit: int = 0
    refusal_code_pass: int | None = None

    # Citations (Structural)
    citations_count: int = 0
    citation_required: bool = False
    c_valid: bool = True
    c_scope: bool = True
    c_fabricated_dropped_count: int = 0
    c_quote_rate: float | None = None
    c_bbox_rate: float | None = None
    citation_coverage: float | None = None
    citation_structural_pass: bool = True

    # Performance
    iteration_steps: int = 0
    tool_calls_count: int = 0
    ttft_ms: float | None = None
    total_ms: float | None = None
    prompt_tokens: int = 0
    cached_tokens: int = 0
    completion_tokens: int = 0
    cache_hit_ratio_all: float | None = None
    cache_hit_ratio_step2_plus: float | None = None

    # --- Scorer v2.0 (G4.2 / G4.3 / G4.6); all optional so v1.x score files still load ---
    scorer_version: str | None = None
    # Weighted fact score (required fact = 2x), fact-level AND of numeric + keyword conditions.
    fact_score: float | None = None
    # True when every `required` fact is satisfied; when False `fact_score` is capped below 0.5.
    fact_required_all: bool | None = None
    fact_matches: dict[str, bool] = Field(default_factory=dict)
    # Entity-anchor rejections: numeric facts whose number is present but NOT near an anchor.
    fact_anchor_misses: list[str] = Field(default_factory=list)
    # Finding key numbers (J8 code side): finding id -> {"found": n, "total": m, "via_calc": k}.
    finding_key_numbers: dict[str, dict[str, int]] = Field(default_factory=dict)
    finding_key_numbers_rate: float | None = None
    ttft_first_event_ms: float | None = None
    ttft_first_progress_ms: float | None = None
    # Latency split by step (ms): gate, llm (sum of LLM turns), tools (sum), stream tail, plus detail list.
    latency_gate_ms: float | None = None
    latency_llm_ms: float | None = None
    latency_tool_ms: float | None = None
    latency_final_ms: float | None = None
    latency_steps: list[dict[str, Any]] = Field(default_factory=list)
    cost_usd: float | None = None


# ---------------------------------------------------------------------------
# Stage 3: Judge Metrics Schemas
# ---------------------------------------------------------------------------


class SingleJudgeResult(BaseModel):
    judge_model: str
    metric_id: str  # J1..J8
    score: float | None = None
    discrete_score: float | None = None  # e.g. 1.0 / 0.5 / 0.0 for J1
    raw_json: dict[str, Any] = Field(default_factory=dict)
    cached: bool = False
    error: str | None = None


class MetricJudgeConsensus(BaseModel):
    metric_id: str
    primary: SingleJudgeResult | None = None
    secondary: SingleJudgeResult | None = None
    tiebreaker: SingleJudgeResult | None = None
    final_score: float | None = None
    final_discrete_score: float | None = None
    disagreement_flag: bool = False
    judge_diff: float | None = None


class JudgeScoreRecord(BaseModel):
    question_id: str
    group: GroupLetter
    run_idx: int
    turn_id: str | None = None
    j1_correctness: MetricJudgeConsensus | None = None
    j2_faithfulness: MetricJudgeConsensus | None = None
    j3_citation: MetricJudgeConsensus | None = None
    j4_reasoning: MetricJudgeConsensus | None = None
    j5_refusal: MetricJudgeConsensus | None = None
    j6_retrieval: MetricJudgeConsensus | None = None
    j7_root_cause: MetricJudgeConsensus | None = None
    j8_finding_recall: MetricJudgeConsensus | None = None
    judge_vs_code_conflict: bool = False
