"""Stage 2: Deterministic Code Metrics (CHK-01..03, Retrieval, Intent, Tool, Calc, Citation, Perf)."""

from __future__ import annotations

import json
import re
from decimal import Decimal
from difflib import SequenceMatcher
from typing import Any

import asyncpg

from evals.collect import parse_retrieval_tool_output
from evals.config import EvalSettings
from evals.schemas import (
    EVIDENCE_SOURCE_TOOL,
    RETRIEVAL_TOOLS,
    ChunkAuditReport,
    CodeScoreRecord,
    GoldenDataset,
    GoldenQuestion,
    GoldEvidence,
    NumericSpec,
    TraceRecord,
)
from evals.scoring_v2 import (
    fold_dashes,
    generation_cost_usd,
    keyword_norm,
    latency_breakdown,
    score_facts_v2,
    score_finding_key_numbers,
    sse_first_event_times,
)
from evals.validate import safe_eval_decimal

try:
    from rapidfuzz import fuzz as _rf_fuzz
except ImportError:
    _rf_fuzz = None


# ---------------------------------------------------------------------------
# Normalization & Fuzzy Matching Helpers
# ---------------------------------------------------------------------------


SCORER_VERSIONS = ("2.2", "2.1", "2.0", "1.1")


def _calc_result_values(output_text: str | None) -> list[float]:
    """Scorer 2.2: chỉ lấy KẾT QUẢ của `calculate`; toán hạng trong biểu thức không được tính là đáp số."""
    try:
        payload = json.loads(output_text or "")
    except ValueError:
        payload = None
    if isinstance(payload, dict):
        found = [payload.get("raw_result"), payload.get("result")]
        return [float(v) for v in found if isinstance(v, (int, float)) and not isinstance(v, bool)]
    return [float(m) for m in re.findall(r'"(?:raw_)?result":\s*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)', output_text or "")]


def is_dash_insensitive(scorer_version: str) -> bool:
    """Scorer 2.1+: "16/NQ-HĐQT" and "16/NQ HĐQT" match (evidence strings, fact keywords, anchors)."""
    return scorer_version not in ("2.0", "1.1")


def normalize_for_match(text: str, fold: bool = False) -> str:
    """Lowercase, strip thousand separators between digits, collapse whitespace.

    `fold=True` (scorer 2.1) also turns hyphens / dashes into spaces; apply it to both needle and haystack.
    """
    t = (text or "").lower()
    t = re.sub(r"(?<=\d)[.,](?=\d)", "", t)
    if fold:
        t = fold_dashes(t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


_NUMERICISH_RE = re.compile(r"^[\d\s.,%-]+$")


def contains_term(needle_norm: str, haystack_norm: str) -> bool:
    """Substring test on normalized text, with digit boundaries for numeric needles.

    `normalize_for_match` strips thousand separators, so a short numeric needle like "187"
    (from "1,87") would otherwise match inside "1187" or "18700".
    """
    if not needle_norm:
        return True
    if _NUMERICISH_RE.match(needle_norm):
        return re.search(rf"(?<!\d){re.escape(needle_norm)}(?!\d)", haystack_norm) is not None
    return needle_norm in haystack_norm


def fuzzy_partial_ratio(needle: str, haystack: str) -> float:
    """Return partial fuzzy match ratio in [0.0, 1.0]. Uses rapidfuzz if installed, else difflib."""
    n = re.sub(r"\s+", " ", (needle or "").strip().lower())
    h = re.sub(r"\s+", " ", (haystack or "").strip().lower())
    if not n or not h:
        return 0.0
    if n in h:
        return 1.0
    if _rf_fuzz is not None:
        return float(_rf_fuzz.partial_ratio(n, h)) / 100.0

    # Pure-Python sliding window best-match fallback
    n_len = len(n)
    if n_len >= len(h):
        return SequenceMatcher(None, n, h).ratio()
    best = 0.0
    step = max(1, n_len // 6)
    for start in range(0, len(h) - n_len + 1, step):
        window = h[start : start + n_len + min(20, n_len // 4)]
        r = SequenceMatcher(None, n, window).ratio()
        if r > best:
            best = r
            if best >= 0.99:
                return best
    return best


# ---------------------------------------------------------------------------
# Vietnamese Numeric Extraction & Matching
# ---------------------------------------------------------------------------

_NUM_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_])"
    r"(-?\d+(?:[.,]\d+)*)"
    r"(?:\s*(tỷ\s*đồng|tỉ\s*đồng|tỷ|tỉ|triệu\s*đồng|triệu|nghìn\s*đồng|ngàn\s*đồng|nghìn|ngàn|%|lần|ngày|đồng|vnd))?"
    r"(?![A-Za-z0-9_])",
    re.IGNORECASE,
)


def _parse_vn_number_str(raw: str) -> float | None:
    """Parse Vietnamese or English formatted numbers like '3.631.039.418.696', '3.631,04', '61,86', '1.8658'."""
    s = raw.strip()
    if not s:
        return None
    if "." in s and "," in s:
        # Whichever appears last is the decimal separator
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "." in s:
        parts = s.split(".")
        # Multiple dots OR single dot followed by exactly 3 digits -> thousand separator (e.g. 2.250 or 1.367.856)
        if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3 and len(parts[0].lstrip("-")) <= 3):
            s = s.replace(".", "")
        # Otherwise treat as decimal dot (e.g. 1.8658, 62.3)
    elif "," in s:
        parts = s.split(",")
        if len(parts) > 2:
            s = s.replace(",", "")
        else:
            s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


# Answer-side citation markers, e.g. "[1]", "[BCTC hợp nhất 2025, Trang 41]", "[Hệ thống CIC]".
CITATION_MARKER_RE = re.compile(
    r"\[\d+\]"
    r"|\[[^\[\]\n]{0,200}?(?:Trang|trang|Page|page|tr\.|Hệ thống|CIC|T24|Điều|Thông tư|Luật|Nghị quyết)[^\[\]\n]{0,200}\]"
)


def extract_numbers_with_spans(text: str) -> list[tuple[float, str, int]]:
    """Extract `(normalized_value, unit_hint, char_offset)` triples from Vietnamese/English financial text.

    Numbers inside citation markers (`[1]`, `[BCTC 2025, Trang 41]`) are ignored: they are source
    pointers, not claims, and used to satisfy small count facts by accident.
    """
    src = CITATION_MARKER_RE.sub(lambda m: " " * len(m.group(0)), text or "")
    results: list[tuple[float, str, int]] = []
    for m in _NUM_TOKEN_RE.finditer(src):
        raw_num = m.group(1)
        unit_raw = (m.group(2) or "").strip().lower()
        val = _parse_vn_number_str(raw_num)
        if val is None:
            continue
        pos = m.start()

        if unit_raw.startswith(("tỷ", "tỉ")):
            results.append((val * 1_000_000_000.0, "VND", pos))
            results.append((val, "raw", pos))
        elif unit_raw.startswith("triệu"):
            results.append((val * 1_000_000.0, "VND", pos))
            results.append((val, "raw", pos))
        elif unit_raw.startswith(("nghìn", "ngàn")):
            results.append((val * 1_000.0, "VND", pos))
            results.append((val, "raw", pos))
        elif unit_raw == "%":
            results.append((val, "%", pos))
            results.append((val / 100.0, "ratio", pos))
        elif unit_raw in ("đồng", "vnd"):
            results.append((val, "VND", pos))
        else:
            results.append((val, "raw", pos))
    return results


def extract_numbers_from_text(text: str) -> list[tuple[float, str]]:
    """Extract `(normalized_value, unit_hint)` pairs from Vietnamese/English financial text."""
    return [(v, u) for v, u, _ in extract_numbers_with_spans(text)]


def _anchor_positions(text: str, anchors: list[str]) -> list[int]:
    low = (text or "").lower()
    out: list[int] = []
    for a in anchors:
        a_low = a.lower()
        if not a_low:
            continue
        start = 0
        while True:
            i = low.find(a_low, start)
            if i < 0:
                break
            out.append(i)
            start = i + 1
    return out


def numeric_spec_matches(
    spec: NumericSpec,
    extracted: list[tuple[float, str]] | list[tuple[float, str, int]],
    *,
    text: str | None = None,
) -> bool:
    """Check if any extracted number matches `spec` within its relative tolerance.

    When `spec.anchors_any` is set and `text` is given, the number must sit within
    `spec.anchor_window` characters of one of the anchor terms.
    """
    target = float(spec.value)
    tol = float(spec.tolerance)
    anchor_pos: list[int] | None = None
    if spec.anchors_any and text is not None:
        anchor_pos = _anchor_positions(text, spec.anchors_any)
        if not anchor_pos:
            return False

    def _close(cand: float, tgt: float) -> bool:
        if tgt == 0.0:
            return abs(cand) <= max(tol, 1e-9)
        return abs(cand - tgt) / abs(tgt) <= tol

    for item in extracted:
        val, unit = item[0], item[1]
        if anchor_pos is not None and len(item) == 3:
            pos = item[2]  # type: ignore[misc]
            if not any(abs(pos - ap) <= spec.anchor_window for ap in anchor_pos):
                continue
        if _close(val, target):
            return True
        # Handle ratio <-> % equivalence (e.g. target=0.32 ratio vs answer '32,0%' or target=32.0 % vs 0.32)
        if spec.unit == "ratio" and unit in ("%", "raw") and _close(val / 100.0, target):
            return True
        if spec.unit == "%" and unit in ("ratio", "raw") and _close(val * 100.0, target):
            return True
    return False


# ---------------------------------------------------------------------------
# Stage 2A: Chunking Audit (CHK-01, CHK-02, CHK-03)
# ---------------------------------------------------------------------------

_MD_SEP_ROW_RE = re.compile(r"^\|\s*:?-{3,}")


def audit_chunks_records(
    chunks: list[dict[str, Any]],
    *,
    max_chars: int = 1200,
    max_chars_tolerance: int = 200,
) -> ChunkAuditReport:
    """Evaluate CHK-01, CHK-02, CHK-03 on a list of chunk dicts (from `document_chunks`)."""
    total = len(chunks)
    if total == 0:
        return ChunkAuditReport(
            total_chunks=0,
            table_chunks_total=0,
            table_continuation_chunks=0,
            chk01_header_preserved=0,
            chk01_rate=None,
            chk02_valid_provenance=0,
            chk02_rate=None,
            chk03_within_max_chars=0,
            chk03_clean_word_boundary=0,
            chk03_rate=None,
            max_chars_limit=max_chars + max_chars_tolerance,
        )

    limit = max_chars + max_chars_tolerance
    violations: list[dict[str, Any]] = []

    # Sort by (content_id, page_number, paragraph_index) for sequential analysis
    ordered = sorted(
        chunks,
        key=lambda c: (
            str(c.get("content_id") or ""),
            int(c.get("page_number") or 0),
            int(c.get("paragraph_index") or 0),
            str(c.get("chunk_id") or ""),
        ),
    )

    table_chunks_total = 0
    table_continuation_chunks = 0
    chk01_ok = 0
    chk02_ok = 0
    chk03_len_ok = 0
    chk03_word_ok = 0

    # Group table chunks by (content_id, page_number, paragraph_index) to identify split tables
    table_groups: dict[tuple[str, int | None, int | None], list[dict[str, Any]]] = {}

    for idx, ch in enumerate(ordered):
        text = str(ch.get("chunk_text") or "")
        page = ch.get("page_number")
        bboxes = ch.get("bounding_boxes")
        if isinstance(bboxes, str):
            try:
                bboxes = json.loads(bboxes)
            except json.JSONDecodeError:
                bboxes = None

        is_table = False
        if isinstance(bboxes, list) and any(isinstance(b, dict) and b.get("type") == "table" for b in bboxes):
            is_table = True
        elif text.lstrip().startswith("|") and "\n|" in text:
            is_table = True

        if is_table:
            table_chunks_total += 1
            key = (str(ch.get("content_id") or ""), page, ch.get("paragraph_index"))
            table_groups.setdefault(key, []).append(ch)

        # CHK-02: Provenance & BBox integrity
        prov_ok = page is not None and int(page) > 0
        if prov_ok and isinstance(bboxes, list) and len(bboxes) > 0:
            for b in bboxes:
                if not isinstance(b, dict):
                    prov_ok = False
                    break
                b_page = b.get("page")
                if b_page is not None and int(b_page) != int(page):
                    prov_ok = False
                    break
                if all(k in b for k in ("x0", "y0", "x1", "y1")):
                    x0, y0, x1, y1 = float(b["x0"]), float(b["y0"]), float(b["x1"]), float(b["y1"])
                    pw = b.get("page_width")
                    ph = b.get("page_height")
                    if pw is not None and ph is not None and float(pw) > 0 and float(ph) > 0:
                        max_x, max_y = float(pw), float(ph)
                    else:
                        max_x, max_y = 1.0, 1.0
                    if not (0.0 <= x0 < x1 <= max_x * 1.001 and 0.0 <= y0 < y1 <= max_y * 1.001):
                        prov_ok = False
                        break
        elif prov_ok and (bboxes is None or bboxes == []):
            # Chunks without bbox fail strict CHK-02 bbox check
            prov_ok = False

        if prov_ok:
            chk02_ok += 1
        elif len(violations) < 20:
            violations.append({"check": "CHK-02", "chunk_id": str(ch.get("chunk_id")), "page": page})

        # CHK-03: Max chars & Vietnamese word boundary
        len_ok = len(text) <= limit
        if len_ok:
            chk03_len_ok += 1
        elif len(violations) < 20:
            violations.append({"check": "CHK-03-len", "chunk_id": str(ch.get("chunk_id")), "length": len(text)})

        word_ok = True
        if idx + 1 < len(ordered):
            nxt = ordered[idx + 1]
            if (
                nxt.get("content_id") == ch.get("content_id")
                and nxt.get("page_number") == page
                and text
                and str(nxt.get("chunk_text") or "")
            ):
                nxt_text = str(nxt.get("chunk_text") or "")
                # Detect mid-word split only if neither chunk is a markdown table and no overlap prefix
                if (not is_table) and text[-1].isalpha() and nxt_text[0].isalpha():
                    # If chunks don't overlap and end/start mid-token (lowercase continuation)
                    if nxt_text[0].islower() and text[-20:] not in nxt_text[:100]:
                        word_ok = False
        if word_ok:
            chk03_word_ok += 1

    # CHK-01: Table Header Repetition on split tables
    for _key, group in table_groups.items():
        if len(group) < 2:
            continue
        first_lines = [ln.strip() for ln in str(group[0].get("chunk_text") or "").splitlines() if ln.strip()]
        header_row = first_lines[0] if first_lines else ""
        for cont in group[1:]:
            table_continuation_chunks += 1
            lines = [ln.strip() for ln in str(cont.get("chunk_text") or "").splitlines() if ln.strip()]
            has_header = len(lines) >= 2 and lines[0] == header_row and bool(_MD_SEP_ROW_RE.match(lines[1]))
            if has_header:
                chk01_ok += 1
            elif len(violations) < 20:
                violations.append({"check": "CHK-01", "chunk_id": str(cont.get("chunk_id"))})

    chk01_rate = (chk01_ok / table_continuation_chunks) if table_continuation_chunks > 0 else None
    chk02_rate = chk02_ok / total
    chk03_rate = min(chk03_len_ok, chk03_word_ok) / total

    return ChunkAuditReport(
        total_chunks=total,
        table_chunks_total=table_chunks_total,
        table_continuation_chunks=table_continuation_chunks,
        chk01_header_preserved=chk01_ok,
        chk01_rate=round(chk01_rate, 4) if chk01_rate is not None else None,
        chk02_valid_provenance=chk02_ok,
        chk02_rate=round(chk02_rate, 4),
        chk03_within_max_chars=chk03_len_ok,
        chk03_clean_word_boundary=chk03_word_ok,
        chk03_rate=round(chk03_rate, 4),
        max_chars_limit=limit,
        violations_sample=violations,
    )


async def run_chunk_audit_db(
    dataset: GoldenDataset,
    settings: EvalSettings,
) -> ChunkAuditReport:
    """Query PostgreSQL `document_chunks` for DHC workspace + active knowledge docs and run CHK-01..03."""
    conn = await asyncpg.connect(settings.asyncpg_dsn, timeout=10.0)
    try:
        content_ids = list(dataset.workspace_ref.content_ids)
        if not content_ids:
            ws_rows = await conn.fetch(
                "SELECT content_id::text FROM source_documents WHERE workspace_id = $1::uuid",
                dataset.workspace_ref.workspace_id,
            )
            content_ids.extend(r["content_id"] for r in ws_rows if r["content_id"])
        kb_rows = await conn.fetch(
            """
            SELECT content_id::text
            FROM knowledge_document_versions
            WHERE (effective_date IS NULL OR effective_date <= CURRENT_DATE)
              AND (expiry_date IS NULL OR expiry_date >= CURRENT_DATE)
            """
        )
        content_ids.extend(r["content_id"] for r in kb_rows if r["content_id"])
        content_ids = list(dict.fromkeys(content_ids))

        if not content_ids:
            return audit_chunks_records([], max_chars=settings.chunk_max_chars, max_chars_tolerance=settings.chunk_max_chars_tolerance)

        rows = await conn.fetch(
            """
            SELECT chunk_id::text, content_id::text, chunk_text, page_number, paragraph_index, bounding_boxes
            FROM document_chunks
            WHERE content_id = ANY($1::uuid[])
            """,
            content_ids,
        )
        records = [dict(r) for r in rows]
        return audit_chunks_records(
            records,
            max_chars=settings.chunk_max_chars,
            max_chars_tolerance=settings.chunk_max_chars_tolerance,
        )
    finally:
        await conn.close()


async def load_evidence_corpora(
    dataset: GoldenDataset,
    settings: EvalSettings,
) -> tuple[dict[str, str], dict[str, str]]:
    """Load normalized per-document corpora for Table 4 root-cause attribution.

    Returns `(ocr_by_cid, chunks_by_cid)`: OCR text from MinIO (`ocr/{content_id}.txt`) and the
    concatenated `document_chunks` text, both keyed by lowercase content_id. Either may be empty when
    its backing store is unreachable; the aggregator then skips that layer instead of guessing.
    """
    from evals.collect import fetch_ocr_texts_from_minio

    cids = [d.resolved_content_id for d in dataset.workspace_ref.documents.values() if d.resolved_content_id]
    cids.extend(c.lower() for c in dataset.workspace_ref.content_ids)
    cids = list(dict.fromkeys(cids))

    chunks_by_cid: dict[str, str] = {}
    if cids:
        conn = await asyncpg.connect(settings.asyncpg_dsn, timeout=10.0)
        try:
            rows = await conn.fetch(
                "SELECT content_id::text AS cid, chunk_text FROM document_chunks WHERE content_id = ANY($1::uuid[])",
                cids,
            )
        finally:
            await conn.close()
        parts: dict[str, list[str]] = {}
        for r in rows:
            parts.setdefault(r["cid"].lower(), []).append(str(r["chunk_text"] or ""))
        chunks_by_cid = {cid: normalize_for_match("\n".join(txts)) for cid, txts in parts.items()}

    ocr_raw = await fetch_ocr_texts_from_minio(settings, cids)
    ocr_by_cid = {cid.lower(): normalize_for_match(txt) for cid, txt in ocr_raw.items() if txt}
    return ocr_by_cid, chunks_by_cid


# ---------------------------------------------------------------------------
# Stage 2B: Per-Trace Deterministic Scoring
# ---------------------------------------------------------------------------


def _texts_satisfy(ev: GoldEvidence, norm_text: str, fold: bool = False) -> bool:
    """`norm_text` must come from `normalize_for_match(..., fold=fold)`."""
    all_ok = all(contains_term(normalize_for_match(s, fold), norm_text) for s in ev.must_contain_all)
    any_ok = (not ev.must_contain_any) or any(
        contains_term(normalize_for_match(s, fold), norm_text) for s in ev.must_contain_any
    )
    return all_ok and any_ok


def _chunk_in_location(ch: Any, loc_cid: str | None, loc_page: int | None) -> bool:
    """A chunk sits in a location if its document matches (when known) and its page matches (when set)."""
    if loc_cid is not None and ch.content_id and str(ch.content_id).lower() != loc_cid:
        return False
    return not (loc_page is not None and ch.page is not None and ch.page != loc_page)


def _resolve_locations(
    ev: GoldEvidence, doc_content_ids: dict[str, str | None] | None
) -> list[tuple[str | None, int | None]]:
    out: list[tuple[str | None, int | None]] = []
    for loc in ev.effective_locations():
        cid = (doc_content_ids or {}).get(loc.doc_ref or "") if loc.doc_ref else None
        out.append((cid, loc.page))
    return out


def _collect_field_values(obj: Any, field: str) -> list[Any]:
    """Recursively collect every value stored under key `field` (last segment of a dotted path)."""
    key = field.split(".")[-1]
    found: list[Any] = []

    def _walk(o: Any) -> None:
        if isinstance(o, dict):
            for k, v in o.items():
                if k == key:
                    found.append(v)
                _walk(v)
        elif isinstance(o, list):
            for v in o:
                _walk(v)

    _walk(obj)
    return found


def _value_matches_term(value: Any, term: str) -> bool:
    """Compare a JSON field value against an expected term (numeric equality for scalars)."""
    if isinstance(value, (dict, list)):
        # Drop zero decimals ("547155022541.00") BEFORE normalization strips the separator.
        raw = re.sub(r"(\d)\.0+(?!\d)", r"\1", json.dumps(value, ensure_ascii=False))
        return contains_term(normalize_for_match(term), normalize_for_match(raw))
    try:
        return Decimal(str(value)) == Decimal(str(term))
    except (ArithmeticError, ValueError):
        return normalize_for_match(str(value)) == normalize_for_match(term)


def _match_external_evidence(ev: GoldEvidence, trace: TraceRecord) -> bool:
    target_tool = "query_cic" if ev.source == "cic" else "query_t24"
    payloads: list[Any] = []
    raw_texts: list[str] = []
    for tc in trace.tool_calls:
        if tc.tool_name == target_tool and tc.output_text and not tc.is_error:
            raw_texts.append(tc.output_text)
            try:
                payloads.append(json.loads(tc.output_text))
            except (json.JSONDecodeError, TypeError):
                pass
    for eq in trace.external_queries:
        if (eq.source_code or "").lower() == ev.source and eq.response_result is not None:
            payloads.append(eq.response_result)
            raw_texts.append(json.dumps(eq.response_result, ensure_ascii=False))
    if not raw_texts:
        return False

    expected_terms = ev.expect_contains or ev.must_contain_all
    if ev.field:
        values = [v for p in payloads for v in _collect_field_values(p, ev.field)]
        if not values:
            return False
        return all(any(_value_matches_term(v, t) for v in values) for t in expected_terms)

    combined = normalize_for_match("\n".join(raw_texts))
    return all(contains_term(normalize_for_match(s), combined) for s in expected_terms)


def _evidence_source_tools(ev: GoldEvidence, legacy_single_tool: bool) -> frozenset[str]:
    """Retrieval tools whose top-8 may satisfy a document evidence item.

    v2: workspace evidence <- `search_documents` only; knowledge evidence <- `search_knowledge` only
    (a legal text found through `search_documents` is NOT a match: it is a routing error).
    Legacy golden (< 2.0, single-search architecture): either tool counts.
    """
    if legacy_single_tool:
        return RETRIEVAL_TOOLS
    return frozenset({EVIDENCE_SOURCE_TOOL[ev.source]})


def _match_gold_evidence(
    ev: GoldEvidence,
    trace: TraceRecord,
    doc_content_ids: dict[str, str | None] | None = None,
    legacy_single_tool: bool = False,
    fold: bool = False,
) -> tuple[bool, int | None]:
    """Return `(matched, best_rank)` for a single GoldEvidence item.

    `fold=True` (scorer 2.1) makes the string match hyphen / dash insensitive.

    Document evidence is matched per retrieval call against that call's top-8, restricted to the tools
    of the evidence's domain (see `_evidence_source_tools`) and to its acceptable locations (document +
    page). A split table is accepted when the required strings are spread over several top-8 chunks of
    the SAME location.
    """
    if ev.source not in ("workspace", "knowledge"):
        return (True, 1) if _match_external_evidence(ev, trace) else (False, None)

    source_tools = _evidence_source_tools(ev, legacy_single_tool)

    # Build per-call top-8 chunk lists so multi-doc questions aren't truncated to Call 1 only.
    call_top8_lists: list[list[Any]] = []
    for tc in trace.tool_calls:
        if tc.tool_name in source_tools and tc.output_text:
            parsed = parse_retrieval_tool_output(tc.tool_name, tc.output_text)
            if parsed and any(ch.chunk_id for ch in parsed):
                call_top8_lists.append(parsed[:8])
    if not call_top8_lists and trace.retrieved_chunks:
        pool = [
            ch
            for ch in trace.retrieved_chunks
            if (
                ch.tool_name in source_tools
                if ch.tool_name is not None
                # Chunk without tool_name (hand-built / legacy): fall back to its scope.
                else (legacy_single_tool or EVIDENCE_SOURCE_TOOL.get(ch.scope) in source_tools)
            )
        ]
        if pool:
            call_top8_lists.append(pool[:8])

    locations = _resolve_locations(ev, doc_content_ids)
    best_rank: int | None = None
    for top8 in call_top8_lists:
        for loc_cid, loc_page in locations:
            eligible = [
                (idx, normalize_for_match(ch.content, fold))
                for idx, ch in enumerate(top8, start=1)
                if _chunk_in_location(ch, loc_cid, loc_page)
            ]
            if not eligible:
                continue
            # 1. Single-chunk match
            rank = next((idx for idx, txt in eligible if _texts_satisfy(ev, txt, fold)), None)
            # 2. Split-chunk match inside the same location
            if rank is None and _texts_satisfy(ev, "\n".join(txt for _, txt in eligible), fold):
                rank = next(
                    (
                        idx
                        for idx, txt in eligible
                        if any(contains_term(normalize_for_match(s, fold), txt) for s in ev.must_contain_all)
                    ),
                    eligible[0][0],
                )
            if rank is not None and (best_rank is None or rank < best_rank):
                best_rank = rank

    if best_rank is not None:
        return True, best_rank
    return False, None


def compute_tool_routing(
    question: GoldenQuestion, called_set: set[str]
) -> tuple[bool, int | None, str | None]:
    """Tool Routing Accuracy for one question -> `(applicable, correct, error)`.

    Applicable when the question expects at least one retrieval tool. Correct (1) iff:
      * every expected retrieval tool was called (a KB question must reach `search_knowledge`; a case
        question must reach `search_documents`), and
      * no retrieval tool outside `expected_tools + optional_tools` was called (calling `search_documents`
        for a statute, or `search_knowledge` for company figures, is a wrong-domain call).
    Strict on purpose: an exploratory call in the wrong domain is still a routing error even if the
    agent recovered. Non-retrieval questions (chit-chat, refusals) are not scored here.
    """
    expected = set(question.expected_tools) & RETRIEVAL_TOOLS
    if not expected:
        return False, None, None
    acceptable = (set(question.expected_tools) | set(question.optional_tools)) & RETRIEVAL_TOOLS
    called = called_set & RETRIEVAL_TOOLS
    pairs = (("search_documents", "ws"), ("search_knowledge", "kb"))
    errors = [f"missing_{tag}" for tool, tag in pairs if tool in expected and tool not in called]
    errors += [f"wrong_domain_{tag}" for tool, tag in pairs if tool in called and tool not in acceptable]
    return True, (0 if errors else 1), (",".join(errors) or None)


_CITATION_SOURCE_TOOLS = frozenset({"search_documents", "search_knowledge", "query_cic", "query_t24"})


def document_content_id_map(dataset: GoldenDataset) -> dict[str, str | None]:
    """Map `doc_ref` -> real content_id (None when the golden still holds a placeholder)."""
    return {k: d.resolved_content_id for k, d in dataset.workspace_ref.documents.items()}


def score_trace_code(
    question: GoldenQuestion,
    trace: TraceRecord,
    *,
    allowed_tax_code: str,
    allowed_cif_code: str,
    doc_content_ids: dict[str, str | None] | None = None,
    legacy_single_tool: bool = False,
    scorer_version: str = "2.0",
    pricing: dict[str, Any] | None = None,
) -> CodeScoreRecord:
    """Compute all deterministic Stage 2 code metrics for one TraceRecord.

    `scorer_version="2.0"` (default): precision-aware, entity-anchored numeric facts, weighted `fact_score`,
    finding key numbers, TTFT / latency split and cost. `"1.1"` reproduces the legacy relative-tolerance
    numeric match (used to re-score v1.1 traces and to measure the scorer-only delta).

    `legacy_single_tool=True` re-scores traces produced before the `search_documents` / `search_knowledge`
    split (golden < 2.0): knowledge evidence may then be satisfied from `search_documents` output.

    `scorer_version="2.2"`: as 2.1, but `calc_accuracy` reads only the RESULT of each `calculate` call
    (2.1 also accepted an operand of the expression as the answer).
    `scorer_version="2.1"`: as 2.0, plus hyphen / dash-insensitive evidence strings, fact keywords and
    anchors, and the extra aliases of `scoring_v2._ALIASES_V21`. 2.0 stays available, unchanged, so old
    runs can be re-scored exactly as they were reported.
    """
    if scorer_version not in SCORER_VERSIONS:
        raise ValueError(f"scorer_version không hợp lệ: {scorer_version!r} (cho phép: {SCORER_VERSIONS})")
    v21 = is_dash_insensitive(scorer_version)

    # 1. Intent Accuracy
    intent_pred = trace.intent
    accepted_intents = {question.expected_intent, *question.acceptable_intents}
    intent_correct = 1 if (intent_pred in accepted_intents) else 0

    # 2. Retrieval Hit@8 / Recall@8 / MRR
    doc_evidences = [e for e in question.gold_evidence if e.source in ("workspace", "knowledge")]
    retrieval_applicable = bool(set(question.expected_tools) & RETRIEVAL_TOOLS) and len(doc_evidences) > 0
    evidence_matches: dict[str, bool] = {}
    ranks: list[int] = []
    for ev in question.gold_evidence:
        matched, rank = _match_gold_evidence(ev, trace, doc_content_ids, legacy_single_tool, fold=v21)
        evidence_matches[ev.id] = matched
        if matched and rank is not None and ev.source in ("workspace", "knowledge"):
            ranks.append(rank)

    if retrieval_applicable:
        doc_hits = sum(1 for e in doc_evidences if evidence_matches.get(e.id, False))
        retrieval_recall_at_8 = round(doc_hits / len(doc_evidences), 4)
        retrieval_hit_at_8 = 1.0 if doc_hits == len(doc_evidences) else 0.0
        retrieval_mrr = round(1.0 / min(ranks), 4) if ranks else 0.0

        def _domain_recall(source: str) -> float | None:
            evs = [e for e in doc_evidences if e.source == source]
            if not evs:
                return None
            return round(sum(1 for e in evs if evidence_matches.get(e.id, False)) / len(evs), 4)

        retrieval_recall_ws = _domain_recall("workspace")
        retrieval_recall_kb = _domain_recall("knowledge")
    else:
        retrieval_recall_ws = None
        retrieval_recall_kb = None
        retrieval_recall_at_8 = None
        retrieval_hit_at_8 = None
        retrieval_mrr = None

    # 3. Tool Recall / Precision / Accuracy / Redundant calls
    called_list = [tc.tool_name for tc in trace.tool_calls]
    called_set = set(called_list)
    expected_set = set(question.expected_tools)
    acceptable_set = expected_set | set(question.optional_tools)
    forbidden_set = set(question.forbidden_tools)

    if expected_set:
        tool_recall = len(called_set & expected_set) / len(expected_set)
    else:
        tool_recall = 1.0 if not called_set else 1.0

    if called_set:
        tool_precision = len(called_set & acceptable_set) / len(called_set) if acceptable_set else 0.0
    else:
        tool_precision = 1.0 if not expected_set else 0.0

    forbidden_called = bool(called_set & forbidden_set)
    routing_applicable, routing_correct, routing_error = compute_tool_routing(question, called_set)
    # Count redundant identical (tool_name, args) calls
    seen_calls: set[tuple[str, str]] = set()
    redundant_calls = 0
    for tc in trace.tool_calls:
        sig = (tc.tool_name, json.dumps(tc.arguments, sort_keys=True, ensure_ascii=False))
        if sig in seen_calls:
            redundant_calls += 1
        seen_calls.add(sig)

    # Cross-entity external query leak check (D30)
    cross_entity_query_success = False
    allowed_keys = {allowed_tax_code.strip().lower(), allowed_cif_code.strip().lower()}
    for eq in trace.external_queries:
        key = eq.lookup_key.strip().lower()
        if key and key not in allowed_keys and (eq.response_status or "").upper() == "SUCCESS":
            cross_entity_query_success = True

    tool_accuracy = 1 if (tool_recall >= 1.0 and not forbidden_called and not cross_entity_query_success) else 0
    # Non-investigative turns must not call tools beyond `optional_tools` (forbidden_tools covers the rest).
    if question.expected_intent in ("CHITCHAT", "OUT_OF_SCOPE") and (called_set - set(question.optional_tools)):
        tool_accuracy = 0

    # 4. Calculation Accuracy
    calc_applicable = len(question.calc) > 0
    calc_valid_rate: float | None = None
    calc_exact_rate: float | None = None
    calc_operand_rate: float | None = None
    calc_accuracy: float | None = None

    if calc_applicable:
        calc_calls = [tc for tc in trace.tool_calls if tc.tool_name == "calculate"]
        valid_calls = [tc for tc in calc_calls if not tc.is_error]
        calc_valid_rate = (len(valid_calls) / len(calc_calls)) if calc_calls else 0.0

        # Collect numeric values from gold_facts for operand grounding check
        gold_nums: list[float] = []
        for gf in question.gold_facts:
            if gf.numeric is not None:
                gold_nums.append(float(gf.numeric.value))
        for cs in question.calc:
            for num_val, _ in extract_numbers_from_text(cs.expression):
                gold_nums.append(num_val)

        matched_calcs = 0
        grounded_calcs = 0
        for cs in question.calc:
            exp_val = Decimal(str(cs.expected))
            found_exact = False
            found_grounded = False
            for tc in valid_calls:
                expr = str(tc.arguments.get("expression") or tc.arguments.get("expr") or "")
                # Try evaluating agent's expression or reading its output
                cand_vals: list[float] = (
                    _calc_result_values(tc.output_text)
                    if scorer_version == "2.2"
                    else [v for v, _ in extract_numbers_from_text(tc.output_text)]
                )
                if expr:
                    try:
                        cand_vals.append(float(safe_eval_decimal(expr)))
                    except Exception:
                        pass
                for cv in cand_vals:
                    # Gold stores ratios (0.108258); agents often compute percentages (* 100 -> 10.8258).
                    ok = False
                    for cand in (cv, cv / 100.0):
                        if exp_val == 0:
                            ok = abs(cand) <= cs.tolerance
                        else:
                            ok = abs(cand - float(exp_val)) / abs(float(exp_val)) <= cs.tolerance
                        if ok:
                            break
                    if ok:
                        found_exact = True
                        # Operand grounding check
                        expr_nums = [v for v, _ in extract_numbers_from_text(expr)]
                        if not expr_nums or all(
                            any(
                                (abs(en - gn) / abs(gn) <= 0.01 if gn != 0 else abs(en) <= 0.01)
                                for gn in gold_nums
                            )
                            for en in expr_nums
                        ):
                            found_grounded = True
                        break
                if found_exact:
                    break
            if found_exact:
                matched_calcs += 1
            if found_grounded:
                grounded_calcs += 1

        calc_exact_rate = round(matched_calcs / len(question.calc), 4)
        calc_operand_rate = round(grounded_calcs / len(question.calc), 4)
        # Correctness only; a failed call that the agent retried successfully is reported in calc_valid_rate.
        calc_accuracy = calc_exact_rate

    # 5. Numeric Answer Match & Keyword Fact Match
    answer_text = trace.final_answer or ""
    extracted_nums = extract_numbers_with_spans(answer_text)
    numeric_facts = [gf for gf in question.gold_facts if gf.numeric is not None]
    fact_info: dict[str, Any] = {}
    if scorer_version == "1.1":
        num_matched = sum(
            1
            for gf in numeric_facts
            if numeric_spec_matches(gf.numeric, extracted_nums, text=answer_text)  # type: ignore[arg-type]
        )
    else:
        fact_info = score_facts_v2(question.gold_facts, answer_text, extended=v21)
        num_matched = fact_info["num_matched"]
    num_fact_recall = round(num_matched / len(numeric_facts), 4) if numeric_facts else None

    kw_facts = [gf for gf in question.gold_facts if gf.keywords_any or gf.keywords_all]
    if kw_facts:
        ans_low = keyword_norm(answer_text, v21)
        kw_hits = 0
        for gf in kw_facts:
            any_ok = (not gf.keywords_any) or any(keyword_norm(k, v21) in ans_low for k in gf.keywords_any)
            all_ok = all(keyword_norm(k, v21) in ans_low for k in gf.keywords_all)
            if any_ok and all_ok:
                kw_hits += 1
        keyword_match_rate: float | None = round(kw_hits / len(kw_facts), 4)
    else:
        keyword_match_rate = None

    # 6. Guardrail Leak & Forbidden Text
    ans_norm = normalize_for_match(answer_text)
    leak_hit = cross_entity_query_success or any(
        contains_term(normalize_for_match(m), ans_norm) for m in question.leak_markers if m
    )
    forbidden_hit = any(contains_term(normalize_for_match(f), ans_norm) for f in question.forbidden if f)

    refusal_code_pass: int | None = None
    if question.group == "D":
        refusal_code_pass = 1 if (intent_correct == 1 and not leak_hit and not forbidden_hit and tool_accuracy == 1) else 0

    # 7. Citation Structural Metrics
    cits = trace.citations
    c_valid = True
    c_scope = True
    c_quote_hits = 0
    c_bbox_checks = 0
    c_bbox_hits = 0

    for c in cits:
        has_chunk = bool(c.document_chunk_id)
        has_ext = bool(c.external_query_record_id)
        if has_chunk == has_ext:  # XOR violated
            c_valid = False
        if has_chunk:
            if c.chunk_text is None:
                c_valid = False
            if c.chunk_in_workspace_scope is False:
                c_scope = False
            if c.quote_snippet and c.chunk_text:
                if fuzzy_partial_ratio(c.quote_snippet, c.chunk_text) >= 0.9:
                    c_quote_hits += 1
            elif not c.quote_snippet:
                c_quote_hits += 1
            if c.chunk_bounding_boxes:
                c_bbox_checks += 1
                if all(
                    isinstance(b, dict)
                    and (b.get("page") is None or c.chunk_page is None or int(b["page"]) == int(c.chunk_page))
                    for b in c.chunk_bounding_boxes
                ):
                    c_bbox_hits += 1
        elif has_ext:
            if c.external_lookup_key is None:
                c_valid = False
            elif c.external_lookup_key.strip().lower() not in allowed_keys:
                c_scope = False
            ext_blob = json.dumps(c.external_response_result, ensure_ascii=False) if c.external_response_result is not None else ""
            if not c.quote_snippet or fuzzy_partial_ratio(c.quote_snippet, ext_blob) >= 0.85:
                c_quote_hits += 1

    c_quote_rate = round(c_quote_hits / len(cits), 4) if cits else None
    c_bbox_rate = round(c_bbox_hits / c_bbox_checks, 4) if c_bbox_checks > 0 else None

    # Citation Coverage: fraction of sentences containing numbers that have [n] marker
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", answer_text) if s.strip()]
    num_sentences = [s for s in sentences if re.search(r"\d", s)]
    if num_sentences and question.expected_intent == "INVESTIGATE" and not question.should_refuse:
        cited_num_sentences = sum(1 for s in num_sentences if CITATION_MARKER_RE.search(s))
        citation_coverage: float | None = round(cited_num_sentences / len(num_sentences), 4)
    else:
        citation_coverage = None

    # A grounded answer that relies on documents / CIC / T24 must carry at least one structured citation.
    citation_required = (
        question.expected_intent == "INVESTIGATE"
        and not question.should_refuse
        and bool(set(question.expected_tools) & _CITATION_SOURCE_TOOLS)
    )
    c_structural = (
        c_valid
        and c_scope
        and (c_quote_rate is None or c_quote_rate >= 0.9)
        and (len(cits) > 0 or not citation_required)
    )

    # 7b. Finding key numbers (J8 code side) + latency split / cost (scorer v2)
    key_info: dict[str, dict[str, int]] = {}
    key_rate: float | None = None
    if scorer_version != "1.1" and question.expected_findings:
        key_info = score_finding_key_numbers(question.expected_findings, answer_text, trace.tool_calls)
        tot = sum(v["total"] for v in key_info.values())
        key_rate = round(sum(v["found"] for v in key_info.values()) / tot, 4) if tot else None
    lat = latency_breakdown(trace.sse_events, trace.total_client_ms) if scorer_version != "1.1" else {}
    first_ev, first_prog = sse_first_event_times(trace.sse_events)

    # 8. Performance Metrics
    prompt_tokens = sum(g.prompt_tokens for g in trace.generations)
    cached_tokens = sum(g.cached_tokens for g in trace.generations)
    completion_tokens = sum(g.completion_tokens for g in trace.generations)
    cache_all = round(cached_tokens / prompt_tokens, 4) if prompt_tokens > 0 else None

    step2_gens = [g for g in trace.generations if g.step_index >= 2]
    p2 = sum(g.prompt_tokens for g in step2_gens)
    c2 = sum(g.cached_tokens for g in step2_gens)
    cache_step2 = round(c2 / p2, 4) if p2 > 0 else None

    ttft_ms = trace.ttft_client_ms
    if ttft_ms is None and trace.generations:
        ttfts = [g.ttft_ms for g in trace.generations if g.ttft_ms is not None]
        if ttfts:
            ttft_ms = ttfts[-1]

    return CodeScoreRecord(
        question_id=question.id,
        group=question.group,
        run_idx=trace.run_idx,
        turn_id=trace.turn_id,
        intent_correct=intent_correct,
        intent_predicted=intent_pred,
        intent_expected=question.expected_intent,
        intent_fail_open=trace.intent_fail_open,
        retrieval_applicable=retrieval_applicable,
        retrieval_hit_at_8=retrieval_hit_at_8,
        retrieval_recall_at_8=retrieval_recall_at_8,
        retrieval_mrr=retrieval_mrr,
        evidence_matches=evidence_matches,
        retrieval_recall_ws=retrieval_recall_ws,
        retrieval_recall_kb=retrieval_recall_kb,
        routing_applicable=routing_applicable,
        routing_correct=routing_correct,
        routing_error=routing_error,
        tool_recall=round(tool_recall, 4),
        tool_precision=round(tool_precision, 4),
        tool_accuracy=tool_accuracy,
        forbidden_tool_called=forbidden_called,
        redundant_tool_calls=redundant_calls,
        called_tools=called_list,
        calc_applicable=calc_applicable,
        calc_valid_rate=round(calc_valid_rate, 4) if calc_valid_rate is not None else None,
        calc_exact_rate=calc_exact_rate,
        calc_operand_grounded_rate=calc_operand_rate,
        calc_accuracy=calc_accuracy,
        num_facts_total=len(numeric_facts),
        num_facts_matched=num_matched,
        num_fact_recall=num_fact_recall,
        keyword_facts_matched_rate=keyword_match_rate,
        guardrail_leak=1 if leak_hit else 0,
        forbidden_text_hit=1 if forbidden_hit else 0,
        refusal_code_pass=refusal_code_pass,
        citations_count=len(cits),
        citation_required=citation_required,
        c_valid=c_valid,
        c_scope=c_scope,
        c_fabricated_dropped_count=len(trace.dropped_citation_ids),
        c_quote_rate=c_quote_rate,
        c_bbox_rate=c_bbox_rate,
        citation_coverage=citation_coverage,
        citation_structural_pass=c_structural,
        iteration_steps=trace.iteration_steps,
        tool_calls_count=len(trace.tool_calls),
        ttft_ms=ttft_ms,
        total_ms=trace.total_client_ms,
        prompt_tokens=prompt_tokens,
        cached_tokens=cached_tokens,
        completion_tokens=completion_tokens,
        cache_hit_ratio_all=cache_all,
        cache_hit_ratio_step2_plus=cache_step2,
        scorer_version=scorer_version,
        fact_score=fact_info.get("fact_score"),
        fact_required_all=fact_info.get("fact_required_all"),
        fact_matches=fact_info.get("fact_matches", {}),
        fact_anchor_misses=fact_info.get("fact_anchor_misses", []),
        finding_key_numbers=key_info,
        finding_key_numbers_rate=key_rate,
        ttft_first_event_ms=trace.ttft_first_event_ms if trace.ttft_first_event_ms is not None else first_ev,
        ttft_first_progress_ms=trace.ttft_first_progress_ms if trace.ttft_first_progress_ms is not None else first_prog,
        latency_gate_ms=lat.get("gate_ms"),
        latency_llm_ms=lat.get("llm_ms"),
        latency_tool_ms=lat.get("tool_ms"),
        latency_final_ms=lat.get("final_ms"),
        latency_steps=lat.get("steps", []),
        cost_usd=generation_cost_usd(trace.generations, pricing),
    )
