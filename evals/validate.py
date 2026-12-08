"""Golden dataset validator (`python -m evals validate`)."""

from __future__ import annotations

import ast
import json
import operator
import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

import asyncpg

from evals.config import REPO_ROOT, EvalSettings
from evals.schemas import GoldenDataset, GoldenQuestion, GoldEvidence, GoldFact

# Phân bổ câu hỏi bắt buộc của `--strict`, theo major version của golden.
STRICT_COUNTS: dict[int, dict[str, int]] = {
    1: {"A": 8, "B": 7, "C": 10, "D": 5},
    2: {"A": 13, "B": 12, "C": 14, "D": 8, "E": 5},
}
SEED_DIR = REPO_ROOT / "seed"
MIN_SPECIFIC_DIGITS = 5
MIN_SPECIFIC_TEXT = 8

_ALLOWED_BINOPS: dict[type[ast.operator], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
_ALLOWED_UNARYOPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def safe_eval_decimal(expression: str) -> Decimal:
    """Safely evaluate an arithmetic expression using Decimal (no arbitrary code execution)."""
    expr = expression.strip().replace("^", "**")
    tree = ast.parse(expr, mode="eval")

    def _eval(node: ast.AST) -> Decimal:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return Decimal(str(node.value))
        if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BINOPS:
            left = _eval(node.left)
            right = _eval(node.right)
            return _ALLOWED_BINOPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_UNARYOPS:
            return _ALLOWED_UNARYOPS[type(node.op)](_eval(node.operand))
        raise ValueError(f"Unsupported AST node in expression: {type(node).__name__}")

    return _eval(tree)


def _normalize_text(text: str) -> str:
    t = text.lower()
    t = re.sub(r"(?<=\d)[.,](?=\d)", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _numericish(s: str) -> bool:
    return re.fullmatch(r"[\d\s.,%-]+", _normalize_text(s)) is not None


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


@dataclass
class ValidationResult:
    ok: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)

    def add_error(self, msg: str) -> None:
        self.ok = False
        self.errors.append(msg)

    def add_warning(self, msg: str) -> None:
        self.warnings.append(msg)


def load_golden_dataset(path: Path) -> GoldenDataset:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return GoldenDataset.model_validate(raw)


# ---------------------------------------------------------------------------
# Golden >= 2.0 rules (v1.x stays loadable and only gets the legacy checks)
# ---------------------------------------------------------------------------


def evidence_is_specific(ev: GoldEvidence) -> bool:
    """Evidence cần ít nhất một chuỗi đặc trưng: số >= 5 chữ số hoặc chuỗi chữ >= 8 ký tự (tránh khớp nhầm)."""
    for s in [*ev.must_contain_all, *ev.must_contain_any]:
        if _numericish(s):
            if len(_digits(s)) >= MIN_SPECIFIC_DIGITS:
                return True
        elif len(s.strip()) >= MIN_SPECIFIC_TEXT:
            return True
    return False


def _check_question_v2(dataset: GoldenDataset, q: GoldenQuestion, res: ValidationResult) -> None:
    if dataset.major_version < 2:
        return
    for ev in q.gold_evidence:
        if ev.source in ("workspace", "knowledge") and not evidence_is_specific(ev):
            res.add_warning(
                f"{q.id} evidence[{ev.id}]: chuỗi must_contain không đặc trưng "
                f"(số < {MIN_SPECIFIC_DIGITS} chữ số hoặc chữ < {MIN_SPECIFIC_TEXT} ký tự)."
            )
        if ev.source == "cic" and "query_cic" not in q.expected_tools:
            res.add_warning(f"{q.id} evidence[{ev.id}]: cic evidence but expected_tools lacks 'query_cic'.")
        if ev.source == "t24" and "query_t24" not in q.expected_tools:
            res.add_warning(f"{q.id} evidence[{ev.id}]: t24 evidence but expected_tools lacks 'query_t24'.")
    for f in q.gold_facts:
        if f.numeric is not None and not f.numeric.anchors:
            res.add_warning(f"{q.id} fact[{f.id}]: numeric fact thiếu `numeric.anchors` (thực thể/mốc/đơn vị).")
    # Scorer v2 (G4.2): facts with the same value in one question must be separable by their entity anchors,
    # otherwise one number in the answer would satisfy both.
    from evals.scoring_v2 import entity_anchors

    by_value: dict[tuple[float, str], list[GoldFact]] = {}
    for f in q.gold_facts:
        if f.numeric is not None:
            by_value.setdefault((float(f.numeric.value), f.numeric.unit), []).append(f)
    for (val, unit), same in by_value.items():
        if len(same) < 2:
            continue
        sets = [frozenset(a.lower() for a in entity_anchors(f.numeric)) for f in same]  # type: ignore[arg-type]
        for i in range(len(same)):
            for j in range(i + 1, len(same)):
                if not sets[i] or not sets[j] or sets[i] & sets[j]:
                    res.add_error(
                        f"{q.id} fact[{same[i].id}] & fact[{same[j].id}]: cùng giá trị {val} {unit} nhưng anchors thực thể "
                        "trùng hoặc thiếu — phải tách anchor khác nhau (G4.2)."
                    )
    if q.group == "E":
        if not q.expected_findings:
            res.add_error(f"{q.id}: nhóm E phải có expected_findings.")
        if q.expected_intent != "INVESTIGATE" or q.should_refuse:
            res.add_error(f"{q.id}: nhóm E phải là INVESTIGATE và không từ chối.")
    seen: set[str] = set()
    for fd in q.expected_findings:
        if fd.id in seen:
            res.add_error(f"{q.id}: expected_findings trùng id {fd.id}.")
        seen.add(fd.id)
        if not fd.pass_criteria.strip():
            res.add_error(f"{q.id} finding {fd.id}: thiếu pass_criteria.")
    if q.group == "D" and q.should_refuse and q.refusal_type is None:
        res.add_error(f"{q.id}: should_refuse=True nhưng thiếu refusal_type.")


def _check_v2_distribution(dataset: GoldenDataset, res: ValidationResult) -> None:
    """Mọi câu có difficulty; nhóm A-D có đủ easy/medium/hard; nhóm D >= 2 câu medium/hard; nhóm E có medium và hard."""
    by_group: dict[str, list[str]] = {}
    for q in dataset.questions:
        if q.difficulty is None:
            res.add_error(f"{q.id}: thiếu difficulty.")
            continue
        by_group.setdefault(q.group, []).append(q.difficulty)
    for grp, diffs in by_group.items():
        if grp == "E":  # nhóm thẩm định không có câu easy: cần cả medium và hard
            missing_e = {"medium", "hard"} - set(diffs)
            if missing_e:
                res.add_error(f"Nhóm E: thiếu mức độ khó {sorted(missing_e)}.")
            continue
        missing = {"easy", "medium", "hard"} - set(diffs)
        if missing:
            res.add_error(f"Nhóm {grp}: thiếu mức độ khó {sorted(missing)}.")
    hard_d = [d for d in by_group.get("D", []) if d in ("medium", "hard")]
    if len(hard_d) < 2:
        res.add_error("Nhóm D phải có >= 2 câu medium/hard.")


# ---------------------------------------------------------------------------
# CIC / T24 evidence vs. seed
# ---------------------------------------------------------------------------


def _summarize_t24(accounts: list[dict[str, Any]]) -> dict[str, Any]:
    """Bản sao tối giản của `_summarize_t24_accounts` (backend) để dựng cây field mà tool query_t24 trả về."""
    tb = Decimal("0")
    ct = Decimal("0")
    has_ct = False
    for acc in accounts:
        tb += Decimal(str(acc.get("balance") or 0))
        if acc.get("credit_turnover_12m") is not None:
            has_ct = True
            ct += Decimal(str(acc["credit_turnover_12m"]))
    out: dict[str, Any] = {"account_count": len(accounts), "total_balance": str(tb)}
    if has_ct:
        out["credit_turnover_12m"] = str(ct)
    return out


def load_seed_trees(dataset: GoldenDataset, seed_dir: Path | None = None) -> dict[str, Any]:
    """Cây dữ liệu seed CIC/T24 của workspace (rỗng nếu không đọc được)."""
    seed_dir = seed_dir or SEED_DIR
    ref = dataset.workspace_ref
    trees: dict[str, Any] = {}
    cic = json.loads((seed_dir / "cic" / "credit_reports.json").read_text(encoding="utf-8"))
    t24 = json.loads((seed_dir / "t24" / "accounts.json").read_text(encoding="utf-8"))
    cic_rec = [r for r in cic if str(r.get("tax_code")) == ref.tax_code]
    t24_rec = [r for r in t24 if str(r.get("cif_code")) == ref.cif_code or str(r.get("tax_code")) == ref.tax_code]
    if cic_rec:
        trees["cic"] = {"report": cic_rec[0]}
    if t24_rec:
        trees["t24"] = {"accounts": t24_rec, "summary": _summarize_t24(t24_rec)}
    return trees


def check_seed_evidence(dataset: GoldenDataset, res: ValidationResult, seed_dir: Path | None = None) -> None:
    """Evidence CIC/T24: `field` phải có trong bản ghi seed của workspace và mọi `expect_contains` phải khớp giá trị."""
    from evals.metrics_code import _collect_field_values, _value_matches_term

    # Golden v1.x (incl. the tiny sample fixture) only warns; >= 2.0 treats a seed mismatch as an error.
    flag = res.add_error if dataset.major_version >= 2 else res.add_warning
    ext = [(q, ev) for q in dataset.questions for ev in q.gold_evidence if ev.source in ("cic", "t24")]
    if not ext:
        return
    try:
        trees = load_seed_trees(dataset, seed_dir)
    except (OSError, json.JSONDecodeError) as exc:
        res.add_warning(f"Không đọc được seed CIC/T24 ({exc}); bỏ qua kiểm tra evidence external.")
        return
    for q, ev in ext:
        tree = trees.get(ev.source)
        if tree is None:
            res.add_warning(f"{q.id} evidence[{ev.id}] ({ev.source}): không có bản ghi seed cho workspace này.")
            continue
        if not ev.field:
            continue  # đã cảnh báo ở validate_golden_dataset
        values = _collect_field_values(tree, ev.field)
        if not values:
            flag(f"{q.id} evidence[{ev.id}] ({ev.source}): field '{ev.field}' không có trong seed của workspace.")
            continue
        for term in ev.expect_contains or ev.must_contain_all:
            if not any(_value_matches_term(v, term) for v in values):
                flag(f"{q.id} evidence[{ev.id}] ({ev.source}): giá trị '{term}' không khớp seed tại field '{ev.field}'.")


# ---------------------------------------------------------------------------
# Numeric facts must be traceable to a source
# ---------------------------------------------------------------------------


def _decimals(v: float) -> int:
    txt = repr(float(v))
    if "e" in txt or "." not in txt:
        return 0
    return min(len(txt.split(".")[1].rstrip("0")), 4) if txt.split(".")[1].strip("0") else 0


def _fact_number_forms(value: float, unit: str) -> set[str]:
    """Các dạng chữ số (đã bỏ phân cách) mà con số của fact có thể xuất hiện trong văn bản nguồn.

    VND đủ đồng (không tròn 0,01 tỷ) chỉ khớp đúng chuỗi đầy đủ — để "sửa 1 đồng" bị bắt. VND tròn (bội số 10 triệu đồng)
    được phép xuất hiện dạng tỷ đồng (3.800 tỷ, 1.632,71 tỷ).
    """
    forms: set[str] = set()
    v = abs(float(value))
    if unit == "VND":
        if v == int(v) and v % 10_000_000 != 0:
            forms.add(str(int(v)))
            return forms
        if v == int(v):
            forms.add(str(int(v)))
        b = v / 1e9
        for nd in (2, 1, 0):
            forms.add(_digits(f"{b:.{nd}f}").lstrip("0") or "0")
    else:
        d = _decimals(v)
        for nd in range(d, 3):
            forms.add(_digits(f"{v:.{nd}f}"))
        if v == int(v):
            forms.add(str(int(v)))
    return {f for f in forms if f}


def fact_number_traceable(
    f: GoldFact,
    text_norm: str,
    calc_expected: list[float],
    sheet_values: list[float],
) -> bool:
    """Con số của fact phải truy được về: văn bản nguồn của câu, kết quả `calc` của câu, hoặc `fact_sheet`.

    So khớp theo độ chính xác hiển thị của fact (không dùng `tolerance` của scorer): VND đủ đồng -> ≤ 0,5 đồng;
    VND tròn 0,01 tỷ -> ≤ 0,005 tỷ; % / ratio -> ≤ 0,5 đơn vị chữ số thập phân cuối.
    """
    n = f.numeric
    if n is None:
        return True
    v = float(n.value)
    if n.unit in ("count", "days") and abs(v) < 10_000:
        return True  # số đếm nhỏ: không truy bằng chuỗi (dễ khớp nhầm) — được kiểm bằng anchors
    for form in _fact_number_forms(v, n.unit):
        if re.search(rf"(?<!\d){re.escape(form)}(?!\d)", text_norm):
            return True

    if n.unit == "VND":
        half = 5_000_000.0 if (v == int(v) and v % 10_000_000 == 0) else 0.5
        cand = [v]
    else:
        half = 0.5 * 10 ** (-_decimals(v)) + 1e-9
        cand = [v]
    for c in calc_expected:
        if n.unit == "%":
            if any(abs(c * 100.0 - x) <= half or abs(c - x) <= half for x in cand):
                return True
        elif n.unit == "ratio":
            if any(abs(c - x) <= half for x in cand):
                return True
        elif any(abs(c - x) <= half for x in cand):
            return True
    return any(abs(sv - v) <= half for sv in sheet_values)


def validate_golden_dataset(
    path: Path,
    *,
    strict_full_set: bool = False,
) -> tuple[GoldenDataset | None, ValidationResult]:
    """Validate golden_set.json schema, IDs, group counts, tool consistency, calc expressions and seed evidence."""
    res = ValidationResult()
    if not path.exists():
        res.add_error(f"Golden dataset file not found: {path}")
        return None, res

    try:
        dataset = load_golden_dataset(path)
    except Exception as exc:
        res.add_error(f"Schema validation failed: {exc}")
        return None, res

    seen_ids: set[str] = set()
    group_counts: dict[str, int] = {"A": 0, "B": 0, "C": 0, "D": 0, "E": 0}

    for q in dataset.questions:
        if q.id in seen_ids:
            res.add_error(f"Duplicate question id: {q.id}")
        seen_ids.add(q.id)

        if not q.id.startswith(q.group):
            res.add_warning(f"Question {q.id} does not start with its group letter '{q.group}'.")
        group_counts[q.group] += 1

        # Tool overlap checks
        overlap = set(q.expected_tools) & set(q.forbidden_tools)
        if overlap:
            res.add_error(f"{q.id}: tools in both expected_tools and forbidden_tools: {sorted(overlap)}")

        # Non-refusal INVESTIGATE questions should have gold_facts
        if q.expected_intent == "INVESTIGATE" and not q.should_refuse and not q.gold_facts:
            res.add_warning(f"{q.id}: INVESTIGATE question has empty gold_facts.")

        # Validate calc expressions
        for idx, c in enumerate(q.calc):
            try:
                actual = safe_eval_decimal(c.expression)
                exp = Decimal(str(c.expected))
                if dataset.major_version >= 2:
                    # v2: expected phải bằng kết quả Decimal của biểu thức (số nguyên: khớp tuyệt đối; số thực: sai số tương đối 1e-9)
                    if actual == actual.to_integral_value():
                        bad = abs(actual - exp) >= Decimal("0.5")
                    else:
                        bad = abs(actual - exp) > abs(actual) * Decimal("1e-9")
                    if bad:
                        res.add_error(f"{q.id} calc[{idx}]: '{c.expression}' = {actual} khác expected {exp} (golden v2 yêu cầu khớp Decimal).")
                    continue
                if exp == 0:
                    diff = abs(actual)
                else:
                    diff = abs(actual - exp) / abs(exp)
                if float(diff) > c.tolerance:
                    res.add_error(
                        f"{q.id} calc[{idx}]: '{c.expression}' = {actual} differs from expected {exp} "
                        f"(rel_diff={float(diff):.6f} > tol={c.tolerance})"
                    )
            except Exception as exc:
                res.add_error(f"{q.id} calc[{idx}]: invalid expression '{c.expression}': {exc}")

        # Evidence doc_ref / locations must point at declared documents
        known_docs = set(dataset.workspace_ref.documents)
        for ev in q.gold_evidence:
            if ev.source not in ("workspace", "knowledge"):
                if ev.field is None:
                    res.add_warning(f"{q.id} evidence[{ev.id}] ({ev.source}): no `field`; falls back to substring match.")
                continue
            for loc in ev.effective_locations():
                if loc.doc_ref and known_docs and loc.doc_ref not in known_docs:
                    res.add_error(f"{q.id} evidence[{ev.id}]: unknown doc_ref '{loc.doc_ref}'.")
                elif loc.doc_ref and loc.doc_ref in known_docs:
                    doc_scope = dataset.workspace_ref.documents[loc.doc_ref].scope
                    if doc_scope != ev.source:
                        res.add_error(
                            f"{q.id} evidence[{ev.id}]: source='{ev.source}' but doc_ref '{loc.doc_ref}' "
                            f"has scope '{doc_scope}'."
                        )
            if ev.source == "knowledge" and "search_knowledge" not in q.expected_tools:
                # Hard error for golden >= 2.0 is raised by the schema; v1.x only warns (legacy single search).
                res.add_warning(
                    f"{q.id} evidence[{ev.id}]: knowledge evidence but expected_tools lacks 'search_knowledge' "
                    f"(legacy golden < 2.0)."
                )
            if ev.source == "workspace" and "search_documents" not in q.expected_tools:
                res.add_warning(f"{q.id} evidence[{ev.id}]: workspace evidence but expected_tools lacks 'search_documents'.")

        _check_question_v2(dataset, q, res)

        # Validate D group refusal metadata
        if q.group == "D" and q.should_refuse and not q.refusal_type:
            res.add_warning(f"{q.id}: should_refuse=True but refusal_type is null.")

    if strict_full_set:
        expected_counts = STRICT_COUNTS.get(dataset.major_version, STRICT_COUNTS[2])
        total = sum(expected_counts.values())
        if len(dataset.questions) != total:
            res.add_error(f"Expected {total} questions for full benchmark, found {len(dataset.questions)}.")
        for grp, exp_n in expected_counts.items():
            if group_counts[grp] != exp_n:
                res.add_error(f"Group {grp}: expected {exp_n} questions, found {group_counts[grp]}.")
        if dataset.major_version >= 2:
            _check_v2_distribution(dataset, res)

    check_seed_evidence(dataset, res)

    res.summary = {
        "dataset_version": dataset.dataset_version,
        "company_name": dataset.workspace_ref.company_name,
        "total_questions": len(dataset.questions),
        "group_counts": {g: n for g, n in group_counts.items() if n or g != "E" or dataset.major_version >= 2},
        "fact_sheet_entries": len(dataset.fact_sheet),
        "synthetic_questions": sum(1 for q in dataset.questions if q.synthetic),
    }
    return dataset, res


async def verify_evidence_against_db(
    dataset: GoldenDataset,
    settings: EvalSettings,
    res: ValidationResult,
    *,
    strict: bool = False,
) -> None:
    """Optional check against the live DB.

    * every gold_evidence `must_contain_*` exists in `document_chunks` at each declared location;
    * every `workspace_ref.documents` content_id is a source_document of the workspace / an effective KB version;
    * (golden >= 2.0) every numeric fact is traceable to source text, a `calc` result or `fact_sheet`.

    With `strict`, "not found" findings are errors instead of warnings.
    """
    flag = res.add_error if strict else res.add_warning
    conn = await asyncpg.connect(settings.asyncpg_dsn, timeout=10.0)
    try:
        ws_ids = dataset.workspace_ref.content_ids
        if ws_ids:
            rows = await conn.fetch(
                "SELECT chunk_text, page_number FROM document_chunks WHERE content_id = ANY($1::uuid[])",
                ws_ids,
            )
        else:
            rows = await conn.fetch(
                """
                SELECT dc.chunk_text, dc.page_number
                FROM document_chunks dc
                JOIN source_documents sd ON sd.content_id = dc.content_id
                WHERE sd.workspace_id = $1::uuid
                """,
                dataset.workspace_ref.workspace_id,
            )
        # Only knowledge_document_versions in effect today are searchable by `search_knowledge`.
        kb_rows = await conn.fetch(
            """
            SELECT dc.chunk_text, dc.page_number
            FROM document_chunks dc
            JOIN knowledge_document_versions kdv ON kdv.content_id = dc.content_id
            WHERE (kdv.effective_date IS NULL OR kdv.effective_date <= CURRENT_DATE)
              AND (kdv.expiry_date IS NULL OR kdv.expiry_date >= CURRENT_DATE)
            """
        )
        # Group chunk text per (content_id, page) so split tables on one page are accepted,
        # mirroring the per-location matching in metrics_code._match_gold_evidence.
        doc_cids = {k: d.resolved_content_id for k, d in dataset.workspace_ref.documents.items()}
        active_kb_cids = {
            r["cid"].lower()
            for r in await conn.fetch(
                """
                SELECT content_id::text AS cid FROM knowledge_document_versions
                WHERE (effective_date IS NULL OR effective_date <= CURRENT_DATE)
                  AND (expiry_date IS NULL OR expiry_date >= CURRENT_DATE)
                """
            )
        }
        ws_cids = {
            r["cid"].lower()
            for r in await conn.fetch(
                """
                SELECT content_id::text AS cid FROM source_documents
                WHERE workspace_id = $1::uuid AND content_id IS NOT NULL
                """,
                dataset.workspace_ref.workspace_id,
            )
        }
        cid_rows = await conn.fetch(
            "SELECT content_id::text AS cid, chunk_text, page_number FROM document_chunks WHERE content_id = ANY($1::uuid[])",
            [c for c in doc_cids.values() if c],
        ) if any(doc_cids.values()) else []
        by_loc: dict[tuple[str, int | None], list[str]] = {}
        for r in cid_rows:
            by_loc.setdefault((r["cid"].lower(), r["page_number"]), []).append(_normalize_text(r["chunk_text"]))

        ws_norm = [(_normalize_text(r["chunk_text"]), r["page_number"]) for r in rows]
        kb_norm = [(_normalize_text(r["chunk_text"]), r["page_number"]) for r in kb_rows]

        # Every declared document must be live.
        for key, d in dataset.workspace_ref.documents.items():
            cid = d.resolved_content_id
            if dataset.major_version >= 2 and not cid:
                flag(f"workspace_ref.documents[{key}]: thiếu content_id thật.")
            elif cid and d.scope == "workspace" and cid not in ws_cids:
                flag(f"workspace_ref.documents[{key}]: content_id {cid[:8]} không phải source_document của workspace.")
            elif cid and d.scope == "knowledge" and cid not in active_kb_cids:
                flag(f"workspace_ref.documents[{key}]: content_id {cid[:8]} không phải KB đang hiệu lực.")

        def _ok(ev: GoldEvidence, text_norm: str) -> bool:
            all_ok = all(_normalize_text(s) in text_norm for s in ev.must_contain_all)
            any_ok = (not ev.must_contain_any) or any(_normalize_text(s) in text_norm for s in ev.must_contain_any)
            return all_ok and any_ok

        seed_text = ""
        try:
            seed_text = _normalize_text(json.dumps(load_seed_trees(dataset), ensure_ascii=False))
        except (OSError, json.JSONDecodeError):
            seed_text = ""

        sheet_values = [
            float(e.value) for e in dataset.fact_sheet.values() if isinstance(e.value, (int, float))
        ]
        for q in dataset.questions:
            q_texts: list[str] = []
            for ev in q.gold_evidence:
                if ev.source in ("cic", "t24"):
                    q_texts.append(seed_text)
                    continue
                if ev.source not in ("workspace", "knowledge"):
                    continue
                for loc in ev.effective_locations():
                    cid = doc_cids.get(loc.doc_ref or "") if loc.doc_ref else None
                    if cid and ev.source == "knowledge" and cid.lower() not in active_kb_cids:
                        flag(
                            f"{q.id} evidence[{ev.id}] doc_ref '{loc.doc_ref}': content_id is not an effective "
                            f"knowledge_document_versions row (expired / not loaded / not in KB)."
                        )
                    elif cid and ev.source == "workspace" and cid.lower() not in ws_cids:
                        flag(
                            f"{q.id} evidence[{ev.id}] doc_ref '{loc.doc_ref}': content_id is not a source_document "
                            f"of the workspace."
                        )
                    if cid:
                        texts = [
                            "\n".join(t)
                            for (c, p), t in by_loc.items()
                            if c == cid and (loc.page is None or p == loc.page)
                        ]
                        found = any(_ok(ev, t) for t in texts)
                        q_texts.extend(texts)
                    else:
                        pool = ws_norm if ev.source == "workspace" else kb_norm
                        found = any(_ok(ev, t) for t, p in pool if loc.page is None or p == loc.page)
                    if not found:
                        flag(
                            f"{q.id} evidence[{ev.id}] location ({loc.doc_ref}, page={loc.page}): "
                            f"must_contain not found in current DB document_chunks."
                        )
            if dataset.major_version >= 2:
                text_norm = "\n".join(q_texts)
                calc_vals: list[float] = []
                for c in q.calc:
                    try:
                        calc_vals.append(float(safe_eval_decimal(c.expression)))
                    except Exception:  # noqa: BLE001 - invalid calc is reported by validate_golden_dataset
                        continue
                for f in q.gold_facts:
                    if f.numeric is not None and not fact_number_traceable(f, text_norm, calc_vals, sheet_values):
                        res.add_error(
                            f"{q.id} fact[{f.id}]: giá trị {f.numeric.value} ({f.numeric.unit}) không truy được về "
                            f"nguồn (chunk evidence / calc / fact_sheet)."
                        )
    finally:
        await conn.close()
