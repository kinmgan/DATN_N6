"""Baseline RAG một vòng (EVAL-06): prompt lấy từ agent, đọc query, phạm vi tài liệu."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from evals.baseline_rag import (  # noqa: E402
    MAX_QUERIES,
    allowed_content_ids,
    build_answer_system_prompt,
    build_query_system_prompt,
    parse_queries,
)
from evals.schemas import ToolCallTrace  # noqa: E402

from app.modules.investigation.agent.prompts import SYSTEM_PROMPT  # noqa: E402


def test_answer_prompt_keeps_shared_rules_and_drops_agent_tools():
    prompt = build_answer_system_prompt(SYSTEM_PROMPT)
    for shared in ("### 0. ", "### 0b. ", "### 3. ", "### 3c. ", "### 4. ", '"final_answer"', "quote_snippet"):
        assert shared in prompt
    assert "`calculate`" not in prompt
    assert "read_handbook" not in prompt
    assert "7 CÔNG CỤ" not in prompt
    assert prompt.index("### 2. ") < prompt.index("### 3. ")


def test_answer_prompt_fails_loudly_when_agent_prompt_changes():
    with pytest.raises(ValueError):
        build_answer_system_prompt("### 0. Chỉ còn một mục\nabc")


def test_query_prompt_reuses_agent_query_rules():
    prompt = build_query_system_prompt(SYSTEM_PROMPT)
    assert "Mở rộng thuật ngữ kế toán" in prompt
    assert prompt.count("+ Tìm *") == SYSTEM_PROMPT.count("+ Tìm *")


def test_parse_queries_caps_dedupes_and_ignores_unknown_tools():
    items = [{"tool": "search_documents", "query": f"q{i}"} for i in range(6)]
    data = {"queries": [items[0], items[0], {"tool": "calculate", "query": "1+1"}, *items[1:]]}
    queries, fallback = parse_queries(data, "câu hỏi")
    assert not fallback
    assert queries == [("search_documents", f"q{i}") for i in range(MAX_QUERIES)]


def test_parse_queries_fallback_and_empty():
    assert parse_queries(None, "câu hỏi") == (
        [("search_documents", "câu hỏi"), ("search_knowledge", "câu hỏi")],
        True,
    )
    assert parse_queries({"queries": []}, "xin chào") == ([], False)


def test_allowed_content_ids_covers_workspace_and_knowledge():
    out = {"workspace_documents": [{"content_id": "a"}, {"content_id": None}], "knowledge_documents": [{"content_id": "b"}]}
    tc = ToolCallTrace(tool_name="list_documents", output_text=json.dumps(out))
    assert allowed_content_ids([tc]) == {"a", "b"}


def test_compare_blanks_agent_only_metrics_for_baseline(tmp_path):
    from evals.compare import compare_runs

    overall = {"total_runs": 1, "tool_acc": 0.0, "fact_score": 0.5}
    summaries = [
        {"run_tag": "rag", "manifest": {"system": "rag_one_round"}, "overall": overall},
        {"run_tag": "agent", "manifest": {}, "overall": {**overall, "tool_acc": 1.0}},
    ]
    compare_runs(summaries, tmp_path)
    text = (tmp_path / "comparison_summary.md").read_text(encoding="utf-8")
    assert "| Tool Accuracy (policy) | N/A | 100.0% |" in text
    assert "| Hệ thống | rag_one_round | agent |" in text
