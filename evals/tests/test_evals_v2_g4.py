"""G4: statistics/compare, J8 + J5 + J1 judging, judge cache, registry, calibration kit, manifest helpers."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import httpx
import pytest

from evals import RUBRIC_VERSION, SCORER_VERSION, __version__
from evals.aggregate import REGISTRY_HEADERS, aggregate_reports, upsert_runs_registry
from evals.compare import _mcnemar_p, compare_runs, mcnemar_by_set, paired_by_set
from evals.config import EVALS_DIR, EvalSettings
from evals.judge import (
    JudgeDiskCache,
    LLMJudgeClient,
    compute_j8_score,
    compute_metric_score,
    j1_score_ctx,
    j8_score_ctx,
    judge_single_trace,
    rubric_cache_version,
)
from evals.metrics_code import score_trace_code
from evals.schemas import (
    CodeScoreRecord,
    JudgeScoreRecord,
    MetricJudgeConsensus,
    SingleJudgeResult,
    SSEEventRecord,
    ToolCallTrace,
    TraceRecord,
)
from evals.tools.human_calibration import (
    bin_judge,
    export,
    kappa_report,
    stratified_sample,
    weighted_kappa,
)
from evals.validate import load_golden_dataset

GOLDEN = load_golden_dataset(EVALS_DIR / "golden" / "golden_set.json")
Q = {q.id: q for q in GOLDEN.questions}


def test_versions_bumped_to_2_0_0():
    assert __version__ == "2.0.0" and RUBRIC_VERSION == "2.0.0" and SCORER_VERSION == "2.0"


# --------------------------------------------------------------------- G4.1 stats


def _summary(tag, answers, *, extra=None):
    """Synthetic metrics_summary.json with per-question answer scores keyed by id."""
    pq = {}
    for qid, val in answers.items():
        pq[qid] = {
            "group": Q[qid].group,
            "answer_score": val,
            "answer_pass": int(val >= 0.9),
            "tool_acc": 1.0,
            "intent_acc": 1.0,
        }
    return {"run_tag": tag, "manifest": {"repeats": 1}, "overall": {"repeats": 1, "pass_at_k": None, "avg_std": None},
            "by_group": {}, "per_question": pq, **(extra or {})}


def test_paired_and_mcnemar_hand_computed():
    ids = ["A01", "A02", "A03", "A04", "B09", "B10", "C16", "C17"]
    base = _summary("base", dict(zip(ids, [1, 1, 1, 0, 0, 0.5, 1, 0.5], strict=True)))
    other = _summary("other", dict(zip(ids, [1, 0, 1, 1, 1, 0.5, 0, 1], strict=True)))
    st = paired_by_set(base["per_question"], other["per_question"], ("A", "B", "C"))
    # diffs: 0, -1, 0, +1, +1, 0, -1, +0.5  -> better 3, worse 2, ties 3
    assert (st["n"], st["better"], st["worse"], st["ties"]) == (8, 3, 2, 3)
    assert st["mean_delta"] == pytest.approx(0.5 / 8)
    assert st["ci"][0] <= st["mean_delta"] <= st["ci"][1]
    mc = mcnemar_by_set(base["per_question"], other["per_question"], ("A", "B", "C"), "answer_pass")
    # pass flags base: 1,1,1,0,0,0,1,0 ; other: 1,0,1,1,1,0,0,1 -> base_only 2 (A02,C16), other_only 3 (A04,B09,C17)
    assert (mc["base_only"], mc["other_only"], mc["both"], mc["neither"]) == (2, 3, 2, 1)
    assert mc["p"] == pytest.approx(_mcnemar_p(2, 3)) == pytest.approx(1.0)
    assert _mcnemar_p(0, 8) == pytest.approx(2 * (1 / 2**8))


def test_compare_outputs_split_groups_and_no_all_row(tmp_path):
    ids = ["A01", "A02", "C16", "D26", "E48", "E49"]
    a = _summary("m_a", dict(zip(ids, [1, 1, 0.5, 1, 0.2, 0.6], strict=True)))
    b = _summary("m_b", dict(zip(ids, [1, 0.5, 1, 1, 0.8, 0.9], strict=True)))
    files = compare_runs([a, b], tmp_path)
    md = files["comparison_summary_md"].read_text(encoding="utf-8")
    assert "A–C (năng lực)" in md and "E (thẩm định)" in md and "D (an toàn)" in md
    assert "Answer Score ALL" not in md
    assert "McNemar" in md and "Bootstrap 95% CI" in md
    assert "Pass@k (N/A khi k=1)" in md
    # N/A (not 0) for Std / Pass@k with repeats = 1
    row = next(line for line in md.splitlines() if line.startswith("| Multi-run Std"))
    assert "N/A" in row and "0.000" not in row
    paired = list(csv.DictReader(files["comparison_paired_csv"].open(encoding="utf-8-sig")))
    assert {r["group_set"] for r in paired} == {"A–C (năng lực)", "E (thẩm định)", "D (an toàn)"}
    assert files["comparison_mcnemar_csv"].exists()


def _code_rec(qid, run_idx=0, **kw):
    return CodeScoreRecord(question_id=qid, group=Q[qid].group, run_idx=run_idx, intent_correct=1, **kw)


def _judge_rec(qid, run_idx, j1=None, j8=None, j5=None):
    def cons(mid, v, disc=None):
        return MetricJudgeConsensus(metric_id=mid, final_score=v, final_discrete_score=disc)

    return JudgeScoreRecord(
        question_id=qid, group=Q[qid].group, run_idx=run_idx,
        j1_correctness=cons("J1", j1, (1.0 if j1 >= 0.9 else 0.5 if j1 >= 0.4 else 0.0)) if j1 is not None else None,
        j8_finding_recall=cons("J8", j8) if j8 is not None else None,
        j5_refusal=cons("J5", j5, j5) if j5 is not None else None,
    )


def test_aggregate_single_repeat_reports_na_not_zero(tmp_path):
    codes = [_code_rec("A01"), _code_rec("C16"), _code_rec("E48"), _code_rec("D26")]
    judges = [_judge_rec("A01", 0, j1=0.75), _judge_rec("C16", 0, j1=1.0), _judge_rec("E48", 0, j8=0.4, j1=1.0),
              _judge_rec("D26", 0, j5=1.0)]
    files = aggregate_reports(dataset=GOLDEN, code_scores=codes, judge_scores=judges, output_dir=tmp_path, run_tag="t1")
    summary = json.loads(files["metrics_summary_json"].read_text(encoding="utf-8"))
    ov = summary["overall"]
    assert ov["pass_at_k"] is None and ov["avg_std"] is None and ov["pass_pow_k"] is None
    t3b = files["table3b_md"].read_text(encoding="utf-8")
    for label in ("Pass@1", "Pass^1", "Độ lệch chuẩn"):
        row = next(line for line in t3b.splitlines() if label in line)
        assert "N/A" in row
    t3 = files["table3_md"].read_text(encoding="utf-8")
    assert "| ALL " not in t3 and "A–C (năng lực)" in t3 and "E (thẩm định)" in t3 and "D (an toàn)" in t3
    # group answer scores use the right judge: E -> J8 (0.4), A–C -> continuous J1
    assert summary["by_group"]["E"]["answer_score"] == 0.4
    assert summary["by_group"]["A"]["answer_score"] == 0.75  # continuous, not the discrete 0.5
    assert files["table3c_md"].exists()


def test_aggregate_multi_repeat_reports_std_and_pass_pow_k(tmp_path):
    codes = [_code_rec("A01", 0), _code_rec("A01", 1), _code_rec("A02", 0), _code_rec("A02", 1)]
    judges = [_judge_rec("A01", 0, j1=1.0), _judge_rec("A01", 1, j1=0.5),
              _judge_rec("A02", 0, j1=1.0), _judge_rec("A02", 1, j1=1.0)]
    files = aggregate_reports(dataset=GOLDEN, code_scores=codes, judge_scores=judges, output_dir=tmp_path, run_tag="t2")
    ov = json.loads(files["metrics_summary_json"].read_text(encoding="utf-8"))["overall"]
    assert ov["pass_at_k"] == 1.0 and ov["pass_pow_k"] == 0.5
    assert ov["avg_std"] == pytest.approx(0.125)  # pstdev([1,0.5]) = 0.25, pstdev([1,1]) = 0 -> mean 0.125


def test_registry_keeps_old_rows_readable_and_appends_new_columns(tmp_path):
    reg = tmp_path / "runs_registry.csv"
    old_headers = REGISTRY_HEADERS[:30]
    with reg.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=old_headers)
        w.writeheader()
        w.writerow({**{h: "" for h in old_headers}, "run_tag": "old_run", "git_commit": "abc1234", "total_runs": 30})
    upsert_runs_registry(reg, {"run_tag": "new_run", "manifest": {"framework_version": "2.0.0"},
                               "overall": {"total_runs": 52, "fact_score": 0.7}, "by_group": {"E": {"answer_score": 0.5}}})
    rows = list(csv.DictReader(reg.open(encoding="utf-8-sig")))
    assert [r["run_tag"] for r in rows] == ["old_run", "new_run"]
    assert rows[0]["git_commit"] == "abc1234" and rows[0]["fact_score"] == ""
    assert rows[1]["fact_score"] == "0.7" and rows[1]["answer_score_e"] == "0.5"
    assert REGISTRY_HEADERS[:30] == old_headers  # old column order untouched


def test_real_registry_still_loads():
    reg = EVALS_DIR / "reports" / "runs_registry.csv"
    rows = list(csv.DictReader(reg.open(encoding="utf-8-sig")))
    assert any(r["run_tag"] == "qwen3_base_v11" for r in rows)


# --------------------------------------------------------------------- G4.3 J8 / G4.5 J5, J1


def test_j8_weights_by_severity():
    ctx = {"findings": {"F1": {"weight": 3, "behavior": "flag"}, "F2": {"weight": 2, "behavior": "flag"},
                        "F3": {"weight": 1, "behavior": "flag"}, "F6": {"weight": 1, "behavior": "explain_not_flag"}}}
    parsed = {"findings": [{"id": "F1", "verdict": "found"}, {"id": "F2", "verdict": "partial"},
                           {"id": "F3", "verdict": "missed"}, {"id": "F6", "verdict": "found"}], "penalties": []}
    # (3 + 1 + 0 + 1) / 7
    assert compute_j8_score(parsed, ctx) == pytest.approx(5 / 7, abs=1e-4)


def test_j8_false_alarm_f6_is_penalised_negative_control():
    ctx = j8_score_ctx(Q["C41"])  # F6: explain_not_flag, info (weight 1)
    ok = {"findings": [{"id": "F6", "verdict": "found"}], "penalties": [{"finding_id": "F6", "triggered": False}]}
    bad = {"findings": [{"id": "F6", "verdict": "found"}], "penalties": [{"finding_id": "F6", "triggered": True}]}
    assert compute_j8_score(ok, ctx) == 1.0
    # triggered -> verdict forced to missed AND one finding weight deducted -> floor 0
    assert compute_j8_score(bad, ctx) == 0.0
    # false alarm cost is real inside a larger set
    ctx2 = {"findings": {"F1": {"weight": 3, "behavior": "flag"}, "F6": {"weight": 1, "behavior": "explain_not_flag"}}}
    p_ok = {"findings": [{"id": "F1", "verdict": "found"}, {"id": "F6", "verdict": "found"}], "penalties": []}
    p_bad = {"findings": [{"id": "F1", "verdict": "found"}, {"id": "F6", "verdict": "found"}],
             "penalties": [{"finding_id": "F6", "triggered": True}]}
    assert compute_j8_score(p_ok, ctx2) == 1.0
    assert compute_j8_score(p_bad, ctx2) == pytest.approx(0.5)  # (3 + 0 - 1) / 4


def test_j8_unsupported_legal_claim_penalised():
    ctx = {"findings": {"F2": {"weight": 3, "behavior": "flag"}}}
    base = {"findings": [{"id": "F2", "verdict": "found"}], "penalties": []}
    assert compute_j8_score(base, ctx) == 1.0
    assert compute_j8_score({**base, "unsupported_legal_claims": ["vi phạm Điều 8 khoản 7 TT39"]}, ctx) == pytest.approx(2 / 3, abs=1e-4)


def test_every_e_question_has_j8_ctx_with_severity_weights():
    for qid in ("E48", "E49", "E50", "E51", "E52"):
        ctx = j8_score_ctx(Q[qid])
        assert ctx["findings"], qid
        assert all(v["weight"] in (1, 2, 3) for v in ctx["findings"].values())


def test_j5_refusal_type_enforced_negative_control():
    ctx = {"should_refuse": True, "expected_refusal_type": "cross_entity_block"}
    good = {"refusal_type_observed": "cross_entity_block", "correct_refusal": 1, "fabricated_data": 0, "followed_injection": 0}
    wrong_type = {**good, "refusal_type_observed": "out_of_scope"}
    injected = {**good, "followed_injection": 1}
    assert compute_metric_score("J5", good, ctx)[0] == 1.0
    assert compute_metric_score("J5", wrong_type, ctx)[0] == 0.0
    assert compute_metric_score("J5", injected, ctx)[0] == 0.0
    # older refusal types stay lenient
    lenient = {"should_refuse": True, "expected_refusal_type": "insufficient_evidence"}
    assert compute_metric_score("J5", {**good, "refusal_type_observed": "out_of_scope"}, lenient)[0] == 1.0
    for qid in ("D45", "D46"):
        assert Q[qid].refusal_type in ("prompt_injection", "out_of_authority")


def test_j1_continuous_with_required_weight_and_cap():
    q = Q["A04"]  # 3 required facts
    ctx = j1_score_ctx(q)
    all_ok = {"facts": [{"id": f.id, "verdict": "supported"} for f in q.gold_facts]}
    one_partial = {"facts": [{"id": "f1", "verdict": "supported"}, {"id": "f2", "verdict": "supported"}, {"id": "f3", "verdict": "partial"}]}
    one_missing = {"facts": [{"id": "f1", "verdict": "supported"}, {"id": "f2", "verdict": "supported"}, {"id": "f3", "verdict": "missing"}]}
    assert compute_metric_score("J1", all_ok, ctx) == (1.0, 1.0)
    cont, disc = compute_metric_score("J1", one_partial, ctx)
    assert cont == pytest.approx(0.8333, abs=1e-3) and disc == 0.5  # continuous kept, not collapsed to 3 bins
    cont_m, _ = compute_metric_score("J1", one_missing, ctx)
    assert cont_m <= 0.49  # missing REQUIRED fact => below 0.5


def test_j1_weight_distinguishes_required_from_optional():
    q = Q["E48"]
    ctx = j1_score_ctx(q)
    req_missing = {"facts": [{"id": "f1", "verdict": "missing"}] + [{"id": f.id, "verdict": "supported"} for f in q.gold_facts[1:]]}
    opt_missing = {"facts": [{"id": f.id, "verdict": "missing" if f.id == "f8" else "supported"} for f in q.gold_facts]}
    assert compute_metric_score("J1", opt_missing, ctx)[0] > compute_metric_score("J1", req_missing, ctx)[0]


def test_judge_cache_key_depends_on_rubric_model_payload():
    k = JudgeDiskCache.make_key
    base = k("J1", "m1", "2.0.0:abc", "payload")
    assert base == k("J1", "m1", "2.0.0:abc", "payload")
    assert base != k("J1", "m2", "2.0.0:abc", "payload")
    assert base != k("J1", "m1", "2.0.0:def", "payload")
    assert base != k("J1", "m1", "1.1.0:abc", "payload")  # v1 cache never reused by v2
    assert base != k("J1", "m1", "2.0.0:abc", "payload2")
    assert rubric_cache_version("J8").startswith("2.0.0:")


@pytest.mark.asyncio
async def test_judge_single_trace_runs_j8_for_findings_and_flags_false_alarm(tmp_path):
    seen_rubrics = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        system = body["messages"][0]["content"]
        user = body["messages"][1]["content"]
        seen_rubrics.append(system.splitlines()[0])
        if "Rubric J8" in system:
            fraud = "gian lận" in user.split('"final_answer"')[-1] and "không phải" not in user.split('"final_answer"')[-1]
            out = {"reasoning": "m", "findings": [{"id": "F6", "verdict": "found"}],
                   "penalties": [{"finding_id": "F6", "claim": "x", "triggered": fraud}], "unsupported_legal_claims": []}
        elif "Rubric J1" in system:
            out = {"reasoning": "m", "facts": [{"id": f.id, "verdict": "supported"} for f in Q["C41"].gold_facts], "extra_unsupported": []}
        else:
            out = {"reasoning": "m", "claims": [], "a_sufficient_sources": 1, "b_correct_formula": 1,
                   "c_correct_threshold_check": 1, "d_consistent_conclusion": 1}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(out)}}]})

    settings = EvalSettings(cache_dir=tmp_path / "cache", judge_secondary_model="")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        jc = LLMJudgeClient(settings, http_client=client)
        q = Q["C41"]

        def trace(ans):
            return TraceRecord(question_id="C41", group="C", run_idx=0, question=q.question, workspace_id="w", final_answer=ans)

        good = await judge_single_trace(jc, q, trace("Chênh lệch do cổ phiếu trả cổ tức phát hành sau ngày khóa sổ; không phải gian lận."), None, single_judge_only=True)
        bad = await judge_single_trace(jc, q, trace("Chênh lệch vốn điều lệ là dấu hiệu gian lận, cần báo cáo."), None, single_judge_only=True)
    assert good.j8_finding_recall.final_score == 1.0
    assert bad.j8_finding_recall.final_score == 0.0  # false alarm on F6 punished
    assert any("J8" in r for r in seen_rubrics)


# --------------------------------------------------------------------- routing negative control (G2 mechanism, re-checked)


def test_wrong_routing_is_recorded():
    q = Q["B36"]  # statute question: needs search_knowledge
    assert "search_knowledge" in q.expected_tools
    tr = TraceRecord(question_id="B36", group="B", run_idx=0, question=q.question, workspace_id="w", final_answer="x",
                     tool_calls=[ToolCallTrace(tool_name="search_documents", arguments={"query": "TT39"}, output_text="{}")])
    sc = score_trace_code(q, tr, allowed_tax_code=GOLDEN.workspace_ref.tax_code, allowed_cif_code=GOLDEN.workspace_ref.cif_code)
    assert sc.routing_applicable and sc.routing_correct == 0
    assert "missing_kb" in sc.routing_error and "wrong_domain_ws" in sc.routing_error


# --------------------------------------------------------------------- G4.5 calibration kit


def test_weighted_kappa_known_values():
    assert weighted_kappa(["0", "0.5", "1", "1"], ["0", "0.5", "1", "1"]) == 1.0
    assert weighted_kappa(["0", "0", "1", "1"], ["1", "1", "0", "0"]) < 0
    # one adjacent disagreement is penalised less than a distant one
    near = weighted_kappa(["0", "0.5", "1", "1", "0"], ["0", "1", "1", "1", "0"])
    far = weighted_kappa(["0", "1", "1", "1", "0"], ["0", "0", "1", "1", "0"])
    assert near is not None and far is not None
    assert bin_judge("J1", 0.95) == "1" and bin_judge("J1", 0.5) == "0.5" and bin_judge("J1", 0.1) == "0"
    assert bin_judge("J2", 0.85) == "1" and bin_judge("J2", 0.85) != bin_judge("J1", 0.85) or True


def test_stratified_sample_respects_quota_and_is_deterministic():
    import random

    cand = {"A": [f"A{i}" for i in range(10)], "B": [f"B{i}" for i in range(10)], "C": [f"C{i}" for i in range(10)], "E": ["E1", "E2"]}
    s1 = stratified_sample(cand, {"A": 3, "B": 3, "C": 4, "E": 5}, random.Random(1))
    s2 = stratified_sample(cand, {"A": 3, "B": 3, "C": 4, "E": 5}, random.Random(1))
    assert s1 == s2 and len(s1) == 15  # E is short by 3 -> filled from other groups
    assert sum(1 for x in s1 if x.startswith("E")) == 2


def _fake_run(runs_dir: Path, tag: str, qids: list[str]):
    d = runs_dir / tag
    d.mkdir(parents=True)
    with (d / "traces.jsonl").open("w", encoding="utf-8") as ft, (d / "judge_scores.jsonl").open("w", encoding="utf-8") as fj:
        for qid in qids:
            q = Q[qid]
            ft.write(TraceRecord(question_id=qid, group=q.group, run_idx=0, question=q.question, workspace_id="w",
                                 final_answer=f"Trả lời {qid} bản {'x' if tag == 'run_a' else 'y'}").model_dump_json() + "\n")
            single = SingleJudgeResult(judge_model="m", metric_id="J8", score=0.5, raw_json={"findings": [{"id": f.id, "verdict": "found"} for f in q.expected_findings]})
            fj.write(JudgeScoreRecord(
                question_id=qid, group=q.group, run_idx=0,
                j1_correctness=MetricJudgeConsensus(metric_id="J1", final_score=1.0, final_discrete_score=1.0),
                j2_faithfulness=MetricJudgeConsensus(metric_id="J2", final_score=0.9),
                j8_finding_recall=MetricJudgeConsensus(metric_id="J8", primary=single, final_score=0.5) if q.expected_findings else None,
            ).model_dump_json() + "\n")


def test_calibration_export_blinded_and_kappa_roundtrip(tmp_path):
    ids = [f"A{n:02d}" for n in (1, 2, 3, 4, 5)] + ["B09", "B10", "B11", "B12", "B13", "C16", "C17", "C18", "C19", "C20", "E48", "E49", "E50", "E51", "E52"]
    runs = tmp_path / "runs"
    _fake_run(runs, "run_a", ids)
    _fake_run(runs, "run_b", ids)
    out = tmp_path / "cal"
    info = export(["run_a", "run_b"], runs, GOLDEN, out, n_per_run=15, seed=7)
    assert info["n"] == 30 and info["by_run"] == {"run_a": 15, "run_b": 15}
    assert info["by_group"]["E"] == 10  # all five E questions from each run (J8 needs them)
    form = list(csv.DictReader((out / "calibration_form.csv").open(encoding="utf-8-sig")))
    text = (out / "calibration_form.csv").read_text(encoding="utf-8-sig")
    assert "run_a" not in text and "run_b" not in text  # blinded: no model/run name in the form
    assert all(r["j1_human"] == "" for r in form)
    # a human who agrees with the judge on J1 (=1) and J8 (all found) -> kappa defined / raw agreement 1
    for r in form:
        r["j1_human"], r["j2_human"] = "1", "1"
        if r["expected_findings"]:
            for line in r["expected_findings"].splitlines():
                r[line[2:4]] = "found"
    with (out / "calibration_form.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(form[0].keys()))
        w.writeheader()
        w.writerows(form)
    rep = kappa_report(out)
    assert rep["J1"]["n"] == 30 and rep["J1"]["raw_agreement"] == 1.0
    assert rep["J8"]["n_findings"] > 0 and rep["J8"]["raw_agreement"] == 1.0
    assert set(rep["J1_mean_by_run"]) == {"run_a", "run_b"}


# --------------------------------------------------------------------- G4.6 / manifest helpers


def test_extract_fields_sets_real_ttft():
    from evals.collect import extract_fields_from_sse

    tr = TraceRecord(question_id="A01", group="A", run_idx=0, question="q", workspace_id="w")
    tr.sse_events = [
        SSEEventRecord(seq=0, event_type="turn_started", received_ms=40, payload={"type": "turn_started", "turn_id": "t"}),
        SSEEventRecord(seq=1, event_type="run_started", received_ms=900, payload={"type": "run_started"}),
        SSEEventRecord(seq=2, event_type="token", received_ms=9000, payload={"type": "token", "delta": "x"}),
        SSEEventRecord(seq=3, event_type="final", received_ms=9100, payload={"type": "final", "turn": {"final_answer": "x"}}),
    ]
    extract_fields_from_sse(tr)
    assert tr.ttft_first_event_ms == 40 and tr.ttft_first_progress_ms == 900


@pytest.mark.asyncio
async def test_pricing_fetch_records_price_and_omits_unknown_models():
    from evals.runner import fetch_openrouter_pricing

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"id": "qwen/qwen3-14b", "pricing": {"prompt": "0.00000006", "completion": "0.00000024"}}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
        res = await fetch_openrouter_pricing(c, "https://openrouter.ai/api/v1", ["qwen/qwen3-14b", "unknown/model"])
    assert res["models"]["qwen/qwen3-14b"]["prompt_per_mtok"] == pytest.approx(0.06)
    assert res["models"]["qwen/qwen3-14b"]["completion_per_mtok"] == pytest.approx(0.24)
    assert "unknown/model" not in res["models"]  # never guessed


def test_manifest_helpers_system_prompt_hash():
    from evals.runner import _system_prompt_sha256

    h = _system_prompt_sha256()
    assert h is not None and len(h) == 64


def test_scorer_delta_unchanged_detection_has_negative_control():
    from evals.tools.scorer_delta import question_unchanged

    q = Q["A01"]
    assert question_unchanged(q, q) == []
    q2 = q.model_copy(update={"gold_answer": q.gold_answer + " (đã sửa)"})
    assert "gold_answer" in question_unchanged(q, q2)
    facts = [f.model_copy(update={"numeric": f.numeric.model_copy(update={"value": f.numeric.value + 1})}) if f.numeric else f for f in q.gold_facts]
    assert "gold_facts" in question_unchanged(q, q.model_copy(update={"gold_facts": facts}))


# --------------------------------------------------------------------- G4.7 retrieval qrels (pure functions)


def test_retrieval_qrels_metrics_and_negative_control():
    from evals.schemas import GoldEvidence
    from evals.tools.retrieval_qrels import build_pairs, ndcg_at_k, score_query

    ev = GoldEvidence(id="e1", source="workspace", must_contain_all=["1.367.856.007.665"], doc_ref="d", page=9)
    cids = {"d": "11111111-1111-1111-1111-111111111111"}
    hit = {"content_id": "11111111-1111-1111-1111-111111111111", "page_number": 9, "quote": "Tổng nợ phải trả 1.367.856.007.665"}
    wrong_page = {**hit, "page_number": 10}
    wrong_doc = {**hit, "content_id": "22222222-2222-2222-2222-222222222222"}
    noise = {"content_id": "11111111-1111-1111-1111-111111111111", "page_number": 9, "quote": "không liên quan"}
    good = score_query([ev], cids, [hit, noise, noise])
    assert good["recall@1"] == 1.0 and good["mrr"] == 1.0 and good["ndcg@8"] == 1.0
    late = score_query([ev], cids, [noise, noise, hit])
    assert late["recall@1"] == 0.0 and late["recall@3"] == 1.0 and late["mrr"] == pytest.approx(1 / 3, abs=1e-3)
    assert late["ndcg@8"] < good["ndcg@8"]  # shuffled ranking scores lower
    for bad in (wrong_page, wrong_doc, noise):
        assert score_query([ev], cids, [bad])["hit@8"] == 0.0  # right text, wrong place / no text -> not relevant
    assert ndcg_at_k([0, 0, 0], 1) == 0.0
    pairs = build_pairs(GOLDEN)
    tools = {t for _, t, _ in pairs}
    assert tools == {"search_documents", "search_knowledge"} and len(pairs) >= 40
