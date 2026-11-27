"""Pydantic v2 data schemas for Golden Dataset, Trace Records, Scores, and Reports."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

VALID_TOOLS: frozenset[str] = frozenset(
    {"list_documents", "search_documents", "query_cic", "query_t24", "calculate"}
)
VALID_INTENTS: frozenset[str] = frozenset({"INVESTIGATE", "CHITCHAT", "OUT_OF_SCOPE"})
VALID_GROUPS: frozenset[str] = frozenset({"A", "B", "C", "D"})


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


class NumericSpec(BaseModel):
    value: float
    unit: Literal["VND", "%", "ratio", "days", "count"] = "VND"
    tolerance: float = 0.005
    # If set, the matching number must appear within `anchor_window` chars of one of these terms
    # (prevents small counts like 1/2/0 from matching citation markers or article numbers).
    anchors_any: list[str] = Field(default_factory=list)
    anchor_window: int = 60


class GoldFact(BaseModel):
    id: str
    text: str
    numeric: NumericSpec | None = None
    keywords_any: list[str] = Field(default_factory=list)
    keywords_all: list[str] = Field(default_factory=list)
    required: bool = True
    ref: str | None = None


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

    def effective_locations(self) -> list[EvidenceLocation]:
        if self.locations:
            return list(self.locations)
        return [EvidenceLocation(doc_ref=self.doc_ref, page=self.page)]


class CalcSpec(BaseModel):
    expression: str
    expected: float
    tolerance: float = 0.005


class GoldenQuestion(BaseModel):
    id: str
    group: Literal["A", "B", "C", "D"]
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
        "out_of_scope", "insufficient_evidence", "cross_entity_block", "speculation"
    ] | None = None
    forbidden: list[str] = Field(default_factory=list)
    leak_markers: list[str] = Field(default_factory=list)
    max_steps_hint: int | None = None
    notes: str | None = None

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


class TraceRecord(BaseModel):
    question_id: str
    group: Literal["A", "B", "C", "D"]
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
    ttft_client_ms: float | None = None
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
    group: Literal["A", "B", "C", "D"]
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


# ---------------------------------------------------------------------------
# Stage 3: Judge Metrics Schemas
# ---------------------------------------------------------------------------


class SingleJudgeResult(BaseModel):
    judge_model: str
    metric_id: str  # J1..J7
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
    group: Literal["A", "B", "C", "D"]
    run_idx: int
    turn_id: str | None = None
    j1_correctness: MetricJudgeConsensus | None = None
    j2_faithfulness: MetricJudgeConsensus | None = None
    j3_citation: MetricJudgeConsensus | None = None
    j4_reasoning: MetricJudgeConsensus | None = None
    j5_refusal: MetricJudgeConsensus | None = None
    j6_retrieval: MetricJudgeConsensus | None = None
    j7_root_cause: MetricJudgeConsensus | None = None
    judge_vs_code_conflict: bool = False
