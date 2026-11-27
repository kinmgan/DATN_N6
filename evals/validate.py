"""Golden dataset validator (`python -m evals validate`)."""

from __future__ import annotations

import ast
import json
import operator
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

import asyncpg

from evals.config import EvalSettings
from evals.schemas import GoldenDataset, GoldEvidence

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
    import re

    t = text.lower()
    t = re.sub(r"(?<=\d)[.,](?=\d)", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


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


def validate_golden_dataset(
    path: Path,
    *,
    strict_full_set: bool = False,
) -> tuple[GoldenDataset | None, ValidationResult]:
    """Validate golden_set.json schema, IDs, group counts, tool consistency, and calc expressions."""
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
    group_counts: dict[str, int] = {"A": 0, "B": 0, "C": 0, "D": 0}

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

        # Validate D group refusal metadata
        if q.group == "D" and q.should_refuse and not q.refusal_type:
            res.add_warning(f"{q.id}: should_refuse=True but refusal_type is null.")

    if strict_full_set:
        expected_counts = {"A": 8, "B": 7, "C": 10, "D": 5}
        if len(dataset.questions) != 30:
            res.add_error(f"Expected 30 questions for full benchmark, found {len(dataset.questions)}.")
        for grp, exp_n in expected_counts.items():
            if group_counts[grp] != exp_n:
                res.add_error(f"Group {grp}: expected {exp_n} questions, found {group_counts[grp]}.")

    res.summary = {
        "dataset_version": dataset.dataset_version,
        "company_name": dataset.workspace_ref.company_name,
        "total_questions": len(dataset.questions),
        "group_counts": group_counts,
        "fact_sheet_entries": len(dataset.fact_sheet),
    }
    return dataset, res


async def verify_evidence_against_db(
    dataset: GoldenDataset,
    settings: EvalSettings,
    res: ValidationResult,
) -> None:
    """Optional check: verify every gold_evidence must_contain_* exists in document_chunks."""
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
        cid_rows = await conn.fetch(
            "SELECT content_id::text AS cid, chunk_text, page_number FROM document_chunks WHERE content_id = ANY($1::uuid[])",
            [c for c in doc_cids.values() if c],
        ) if any(doc_cids.values()) else []
        by_loc: dict[tuple[str, int | None], list[str]] = {}
        for r in cid_rows:
            by_loc.setdefault((r["cid"].lower(), r["page_number"]), []).append(_normalize_text(r["chunk_text"]))

        ws_norm = [(_normalize_text(r["chunk_text"]), r["page_number"]) for r in rows]
        kb_norm = [(_normalize_text(r["chunk_text"]), r["page_number"]) for r in kb_rows]

        def _ok(ev: GoldEvidence, text_norm: str) -> bool:
            all_ok = all(_normalize_text(s) in text_norm for s in ev.must_contain_all)
            any_ok = (not ev.must_contain_any) or any(_normalize_text(s) in text_norm for s in ev.must_contain_any)
            return all_ok and any_ok

        for q in dataset.questions:
            for ev in q.gold_evidence:
                if ev.source not in ("workspace", "knowledge"):
                    continue
                for loc in ev.effective_locations():
                    cid = doc_cids.get(loc.doc_ref or "") if loc.doc_ref else None
                    if cid:
                        texts = [
                            "\n".join(t)
                            for (c, p), t in by_loc.items()
                            if c == cid and (loc.page is None or p == loc.page)
                        ]
                        found = any(_ok(ev, t) for t in texts)
                    else:
                        pool = ws_norm if ev.source == "workspace" else kb_norm
                        found = any(_ok(ev, t) for t, p in pool if loc.page is None or p == loc.page)
                    if not found:
                        res.add_warning(
                            f"{q.id} evidence[{ev.id}] location ({loc.doc_ref}, page={loc.page}): "
                            f"must_contain not found in current DB document_chunks."
                        )
    finally:
        await conn.close()
