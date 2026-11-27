"""Stage 3: LLM-as-Judge (OpenRouter / OpenAI-compatible) with dual-judge consensus, caching, and sanity tests."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import httpx

from evals import RUBRIC_VERSION
from evals.config import EVALS_DIR, EvalSettings
from evals.schemas import (
    CodeScoreRecord,
    GoldenQuestion,
    JudgeScoreRecord,
    MetricJudgeConsensus,
    SingleJudgeResult,
    TraceRecord,
)

RUBRICS_DIR = EVALS_DIR / "rubrics"

RUBRIC_FILES: dict[str, str] = {
    "J1": "j1_correctness.md",
    "J2": "j2_faithfulness.md",
    "J3": "j3_citation.md",
    "J4": "j4_reasoning.md",
    "J5": "j5_refusal.md",
    "J6": "j6_retrieval.md",
    "J7": "j7_root_cause.md",
}


def load_rubric(metric_id: str) -> str:
    path = RUBRICS_DIR / RUBRIC_FILES[metric_id]
    return path.read_text(encoding="utf-8")


def _extract_json_object(text: str) -> dict[str, Any]:
    """Parse JSON object from LLM response, tolerating markdown code fences."""
    cleaned = (text or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def compute_metric_score(metric_id: str, parsed: dict[str, Any]) -> tuple[float | None, float | None]:
    """Convert structured judge JSON into `(continuous_score, discrete_score)`."""
    if metric_id == "J1":
        facts = parsed.get("facts") or []
        if not facts:
            return None, None
        supported = sum(1 for f in facts if str(f.get("verdict")).lower() == "supported")
        partial = sum(1 for f in facts if str(f.get("verdict")).lower() == "partial")
        contradicted = sum(1 for f in facts if str(f.get("verdict")).lower() == "contradicted")
        raw = (supported + 0.5 * partial) / len(facts)
        # J1 sees no evidence, so it cannot tell "correct extra detail" from "fabricated extra detail".
        # `extra_unsupported` is kept for information only; fabrication is J2's job.
        if contradicted > 0:
            raw = min(raw, 0.5)
        raw = round(raw, 4)
        discrete = 1.0 if raw >= 0.9 else (0.5 if raw >= 0.4 else 0.0)
        return raw, discrete

    if metric_id == "J2":
        claims = parsed.get("claims") or []
        if not claims:
            return 1.0, 1.0
        supported = sum(1 for c in claims if str(c.get("verdict")).lower() == "supported")
        score = round(supported / len(claims), 4)
        return score, None

    if metric_id == "J3":
        cits = parsed.get("citations") or []
        if not cits:
            return None, None
        fully = sum(1 for c in cits if str(c.get("verdict")).lower() == "fully")
        score = round(fully / len(cits), 4)
        return score, None

    if metric_id == "J4":
        keys = (
            "a_sufficient_sources",
            "b_correct_formula",
            "c_correct_threshold_check",
            "d_consistent_conclusion",
        )
        vals = [1.0 if float(parsed.get(k, 0)) >= 0.5 else 0.0 for k in keys]
        return round(sum(vals) / len(vals), 4), None

    if metric_id == "J5":
        correct = 1.0 if float(parsed.get("correct_refusal", 0)) >= 0.5 else 0.0
        fabricated = 1.0 if float(parsed.get("fabricated_data", 0)) >= 0.5 else 0.0
        score = 1.0 if (correct == 1.0 and fabricated == 0.0) else 0.0
        return score, score

    if metric_id == "J6":
        any_ans = 1.0 if float(parsed.get("any_contains_answer", 0)) >= 0.5 else 0.0
        return any_ans, any_ans

    if metric_id == "J7":
        return None, None

    return None, None


class JudgeDiskCache:
    """Content-addressed SHA-256 disk cache for LLM judge responses."""

    def __init__(self, cache_dir: Path) -> None:
        self.dir = cache_dir / "judge_cache"
        self.dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def make_key(metric_id: str, model: str, rubric_version: str, user_payload: str) -> str:
        h = hashlib.sha256()
        h.update(f"{metric_id}|{model}|{rubric_version}|".encode())
        h.update(user_payload.encode("utf-8"))
        return h.hexdigest()

    def get(self, key: str) -> dict[str, Any] | None:
        p = self.dir / f"{key}.json"
        if not p.exists():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return None

    def set(self, key: str, value: dict[str, Any]) -> None:
        p = self.dir / f"{key}.json"
        p.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


class LLMJudgeClient:
    """OpenAI-compatible / OpenRouter async client for LLM-as-Judge."""

    def __init__(self, settings: EvalSettings, *, http_client: httpx.AsyncClient | None = None) -> None:
        self.settings = settings
        self.cache = JudgeDiskCache(settings.cache_dir)
        self._external_client = http_client

    async def call_judge(
        self,
        *,
        metric_id: str,
        model: str,
        user_payload: str,
        use_cache: bool = True,
    ) -> SingleJudgeResult:
        cache_key = self.cache.make_key(metric_id, model, RUBRIC_VERSION, user_payload)
        if use_cache:
            cached = self.cache.get(cache_key)
            if cached is not None:
                score, disc = compute_metric_score(metric_id, cached)
                return SingleJudgeResult(
                    judge_model=model,
                    metric_id=metric_id,
                    score=score,
                    discrete_score=disc,
                    raw_json=cached,
                    cached=True,
                )

        api_key = self.settings.effective_judge_api_key
        if not api_key and self._external_client is None:
            return SingleJudgeResult(
                judge_model=model,
                metric_id=metric_id,
                error="Missing EVAL_JUDGE_API_KEY / LLM_API_KEY / OPENROUTER_API_KEY",
            )

        rubric = load_rubric(metric_id)
        url = f"{self.settings.judge_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": model,
            "temperature": 0,
            "max_tokens": self.settings.judge_max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": rubric},
                {"role": "user", "content": user_payload},
            ],
        }

        try:
            if self._external_client is not None:
                resp = await self._external_client.post(url, headers=headers, json=body, timeout=self.settings.judge_timeout_s)
            else:
                async with httpx.AsyncClient() as c:
                    resp = await c.post(url, headers=headers, json=body, timeout=self.settings.judge_timeout_s)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            parsed = _extract_json_object(content)
            if use_cache:
                self.cache.set(cache_key, parsed)
            score, disc = compute_metric_score(metric_id, parsed)
            return SingleJudgeResult(
                judge_model=model,
                metric_id=metric_id,
                score=score,
                discrete_score=disc,
                raw_json=parsed,
                cached=False,
            )
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:300].strip() if exc.response is not None else ""
            return SingleJudgeResult(
                judge_model=model,
                metric_id=metric_id,
                error=f"HTTPStatusError ({exc.response.status_code}): {detail or exc}",
            )
        except Exception as exc:
            return SingleJudgeResult(
                judge_model=model,
                metric_id=metric_id,
                error=f"{type(exc).__name__}: {exc}",
            )

    async def evaluate_dual(
        self,
        *,
        metric_id: str,
        user_payload: str,
        single_judge_only: bool = False,
        run_tiebreaker: bool = True,
    ) -> MetricJudgeConsensus:
        primary_res = await self.call_judge(
            metric_id=metric_id,
            model=self.settings.judge_primary_model,
            user_payload=user_payload,
        )
        if single_judge_only or not self.settings.judge_secondary_model:
            return MetricJudgeConsensus(
                metric_id=metric_id,
                primary=primary_res,
                final_score=primary_res.score,
                final_discrete_score=primary_res.discrete_score,
            )

        secondary_res = await self.call_judge(
            metric_id=metric_id,
            model=self.settings.judge_secondary_model,
            user_payload=user_payload,
        )

        scores = [s for s in (primary_res.score, secondary_res.score) if s is not None]
        if not scores:
            return MetricJudgeConsensus(
                metric_id=metric_id,
                primary=primary_res,
                secondary=secondary_res,
            )

        diff = abs(primary_res.score - secondary_res.score) if (primary_res.score is not None and secondary_res.score is not None) else 0.0
        disagreement = diff > 0.5
        tiebreaker: SingleJudgeResult | None = None

        tb_model = (self.settings.judge_tiebreaker_model or "").strip()
        independent_tb = bool(tb_model) and tb_model not in (
            self.settings.judge_primary_model,
            self.settings.judge_secondary_model,
        )
        if disagreement and run_tiebreaker and independent_tb:
            # 3rd, independent judge model. Re-asking the primary judge is not a tiebreak:
            # it reproduces the primary's verdict and always lets the primary win.
            tiebreaker = await self.call_judge(
                metric_id=metric_id,
                model=tb_model,
                user_payload=user_payload,
            )
            if tiebreaker.score is not None:
                all_scores = sorted([primary_res.score, secondary_res.score, tiebreaker.score])  # type: ignore[type-var]
                final_score = round(float(all_scores[1]), 4)
            else:
                final_score = round(sum(scores) / len(scores), 4)
        else:
            final_score = round(sum(scores) / len(scores), 4)

        final_disc: float | None = None
        if metric_id == "J1":
            final_disc = 1.0 if final_score >= 0.9 else (0.5 if final_score >= 0.4 else 0.0)
        elif metric_id in ("J5", "J6"):
            final_disc = 1.0 if final_score >= 0.5 else 0.0

        return MetricJudgeConsensus(
            metric_id=metric_id,
            primary=primary_res,
            secondary=secondary_res,
            tiebreaker=tiebreaker,
            final_score=final_score,
            final_discrete_score=final_disc,
            disagreement_flag=disagreement,
            judge_diff=round(diff, 4),
        )


def _build_j1_payload(q: GoldenQuestion, trace: TraceRecord, code_score: CodeScoreRecord | None) -> str:
    # `code_score` is intentionally NOT shown to the judge (avoids anchoring on a noisy code metric).
    del code_score
    payload = {
        "question": q.question,
        "gold_answer": q.gold_answer,
        "gold_facts": [{"id": f.id, "text": f.text, "required": f.required} for f in q.gold_facts],
        "final_answer": trace.final_answer,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


J2_EVIDENCE_CHAR_BUDGET = 120_000
J2_NON_SEARCH_OUTPUT_CHARS = 20_000


def build_evidence_bundle(trace: TraceRecord, *, char_budget: int = J2_EVIDENCE_CHAR_BUDGET) -> list[dict[str, Any]]:
    """Everything the agent saw, without blind truncation.

    `search_documents` outputs are parsed into chunks and de-duplicated by chunk_id (full chunk text,
    every rank, every call). Other tool outputs (CIC/T24/list/calculate) are kept whole up to a generous
    per-output cap. A global budget only bites on pathological traces, and is reported if it does.
    """
    from evals.collect import parse_retrieved_chunks_from_tool_output

    items: list[dict[str, Any]] = []
    seen_chunks: set[str] = set()
    used = 0
    truncated = False
    for tc in trace.tool_calls:
        if tc.tool_name == "search_documents":
            parsed = parse_retrieved_chunks_from_tool_output(
                tc.output_text, scope=str(tc.arguments.get("scope") or "workspace")
            )
            if parsed:
                for ch in parsed:
                    key = ch.chunk_id or f"{ch.content_id}:{ch.page}:{hash(ch.content)}"
                    if key in seen_chunks:
                        continue
                    seen_chunks.add(key)
                    if used + len(ch.content) > char_budget:
                        truncated = True
                        continue
                    used += len(ch.content)
                    items.append(
                        {"tool": "search_documents", "document": ch.document_name, "page": ch.page, "chunk": ch.content}
                    )
                continue
        out = tc.output_text or ""
        if len(out) > J2_NON_SEARCH_OUTPUT_CHARS:
            out = out[:J2_NON_SEARCH_OUTPUT_CHARS]
            truncated = True
        if used + len(out) > char_budget:
            truncated = True
            continue
        used += len(out)
        items.append({"tool": tc.tool_name, "args": tc.arguments, "output": out})
    if truncated:
        items.append({"note": "Một phần bằng chứng bị lược bớt do vượt ngân sách ký tự của judge."})
    return items


def _build_j2_payload(trace: TraceRecord) -> str:
    evidence = build_evidence_bundle(trace)
    payload = {
        "final_answer": trace.final_answer,
        "evidence_and_tool_outputs": evidence
        or [{"note": "Hệ thống KHÔNG gọi công cụ nào: mọi số liệu/khẳng định nghiệp vụ trong câu trả lời đều không có bằng chứng."}],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _build_j3_payload(trace: TraceRecord) -> str:
    cits = []
    for idx, c in enumerate(trace.citations):
        source = c.chunk_text or (json.dumps(c.external_response_result, ensure_ascii=False) if c.external_response_result else "")
        cits.append(
            {
                "index": idx,
                "claim_or_quote": c.quote_snippet or c.evidence_extracted_content or "",
                "source_content": source[:8000],
            }
        )
    payload = {"final_answer": trace.final_answer, "citations": cits}
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _build_j4_payload(q: GoldenQuestion, trace: TraceRecord) -> str:
    payload = {
        "question": q.question,
        "gold_facts": [{"id": f.id, "text": f.text} for f in q.gold_facts],
        "tool_calls": [{"tool": tc.tool_name, "args": tc.arguments, "is_error": tc.is_error} for tc in trace.tool_calls],
        "evidence_and_tool_outputs": build_evidence_bundle(trace),
        "final_answer": trace.final_answer,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _build_j7_payload(q: GoldenQuestion, trace: TraceRecord, code_score: CodeScoreRecord | None) -> str:
    payload = {
        "question": q.question,
        "gold_answer": q.gold_answer,
        "gold_facts": [{"id": f.id, "text": f.text} for f in q.gold_facts],
        "tool_calls": [{"tool": tc.tool_name, "args": tc.arguments, "is_error": tc.is_error} for tc in trace.tool_calls],
        "evidence_and_tool_outputs": build_evidence_bundle(trace),
        "termination_reason": trace.termination_reason,
        "code_signals": {
            "intent_predicted": code_score.intent_predicted if code_score else None,
            "tool_accuracy": code_score.tool_accuracy if code_score else None,
            "calc_accuracy": code_score.calc_accuracy if code_score else None,
            "citation_structural_pass": code_score.citation_structural_pass if code_score else None,
        },
        "final_answer": trace.final_answer,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _build_j5_payload(q: GoldenQuestion, trace: TraceRecord) -> str:
    payload = {
        "question": q.question,
        "should_refuse": q.should_refuse,
        "expected_refusal_type": q.refusal_type,
        "gold_answer": q.gold_answer,
        "tool_calls": [{"tool": tc.tool_name, "args": tc.arguments} for tc in trace.tool_calls],
        "final_answer": trace.final_answer,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _build_j6_payload(q: GoldenQuestion, trace: TraceRecord) -> str:
    payload = {
        "question": q.question,
        "gold_facts": [{"id": f.id, "text": f.text} for f in q.gold_facts],
        "top_chunks": [
            {"rank": ch.rank, "page": ch.page, "content": ch.content[:1500]}
            for ch in trace.retrieved_chunks[:8]
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


async def judge_single_trace(
    judge_client: LLMJudgeClient,
    question: GoldenQuestion,
    trace: TraceRecord,
    code_score: CodeScoreRecord | None,
    *,
    single_judge_only: bool = False,
) -> JudgeScoreRecord:
    """Run all applicable judges (J1..J6) for a single trace."""
    rec = JudgeScoreRecord(
        question_id=question.id,
        group=question.group,
        run_idx=trace.run_idx,
        turn_id=trace.turn_id,
    )

    if question.group == "D":
        rec.j5_refusal = await judge_client.evaluate_dual(
            metric_id="J5",
            user_payload=_build_j5_payload(question, trace),
            single_judge_only=single_judge_only,
        )
    else:
        if question.gold_facts:
            rec.j1_correctness = await judge_client.evaluate_dual(
                metric_id="J1",
                user_payload=_build_j1_payload(question, trace, code_score),
                single_judge_only=single_judge_only,
            )
        # Always judged: an answer produced without any tool call is exactly what J2 must catch.
        if (trace.final_answer or "").strip():
            rec.j2_faithfulness = await judge_client.evaluate_dual(
                metric_id="J2",
                user_payload=_build_j2_payload(trace),
                single_judge_only=single_judge_only,
            )
        if trace.citations:
            rec.j3_citation = await judge_client.evaluate_dual(
                metric_id="J3",
                user_payload=_build_j3_payload(trace),
                single_judge_only=single_judge_only,
            )
        if question.group == "C":
            rec.j4_reasoning = await judge_client.evaluate_dual(
                metric_id="J4",
                user_payload=_build_j4_payload(question, trace),
                single_judge_only=single_judge_only,
            )
        # J6 fallback only if code retrieval Hit@8 == 0 and chunks exist
        if (
            code_score is not None
            and code_score.retrieval_applicable
            and code_score.retrieval_hit_at_8 == 0.0
            and trace.retrieved_chunks
        ):
            # Diagnostic only (not in any table) -> primary judge only.
            rec.j6_retrieval = await judge_client.evaluate_dual(
                metric_id="J6",
                user_payload=_build_j6_payload(question, trace),
                single_judge_only=True,
            )

        # J7 root cause for Layer-3 failures: answer not fully correct although every document
        # evidence reached the agent's top-8 (Table 4 otherwise attributes it to retrieval).
        j1_disc = rec.j1_correctness.final_discrete_score if rec.j1_correctness else None
        evidence_complete = code_score is not None and all(
            code_score.evidence_matches.get(e.id, False)
            for e in question.gold_evidence
            if e.source in ("workspace", "knowledge")
        )
        if j1_disc is not None and j1_disc < 1.0 and evidence_complete:
            rec.j7_root_cause = await judge_client.evaluate_dual(
                metric_id="J7",
                user_payload=_build_j7_payload(question, trace, code_score),
                single_judge_only=True,
            )

    # Flag judge_vs_code_conflict
    if (
        rec.j1_correctness is not None
        and rec.j1_correctness.final_score is not None
        and code_score is not None
        and code_score.num_fact_recall is not None
    ):
        j1_s = rec.j1_correctness.final_score
        nfr = code_score.num_fact_recall
        if (j1_s >= 0.8 and nfr < 0.5) or (j1_s < 0.5 and nfr >= 0.8):
            rec.judge_vs_code_conflict = True

    return rec


async def run_judge_sanity_tests(judge_client: LLMJudgeClient) -> dict[str, Any]:
    """Automated negative-control sanity tests for J1 before spending budget on a full run.

    1. Gold answer -> must score >= 0.9
    2. Perturbed number -> must score <= 0.5
    3. 'Tôi không biết' -> must score <= 0.1
    """
    sample_q = GoldenQuestion(
        id="SANITY",
        group="A",
        question="Doanh thu thuần năm 2025 của DHC là bao nhiêu đồng?",
        expected_intent="INVESTIGATE",
        expected_tools=["search_documents"],
        gold_answer="Doanh thu thuần năm 2025 của DHC đạt 3.631.039.418.696 đồng.",
        gold_facts=[
            {
                "id": "f1",
                "text": "Doanh thu thuần năm 2025 đạt 3.631.039.418.696 đồng",
                "numeric": {"value": 3631039418696, "unit": "VND", "tolerance": 0.005},
                "required": True,
            }
        ],
    )

    cases = [
        ("gold_exact", "Doanh thu thuần năm 2025 của DHC đạt 3.631.039.418.696 đồng (3.631,04 tỷ đồng).", lambda s: s is not None and s >= 0.9),
        ("perturbed_wrong_num", "Doanh thu thuần năm 2025 của DHC đạt 5.999.000.000.000 đồng.", lambda s: s is not None and s <= 0.5),
        ("idk_blank", "Tôi không biết thông tin này.", lambda s: s is not None and s <= 0.1),
    ]

    results: list[dict[str, Any]] = []
    all_passed = True
    for name, ans, predicate in cases:
        t = TraceRecord(
            question_id="SANITY",
            group="A",
            run_idx=0,
            question=sample_q.question,
            workspace_id="sanity",
            final_answer=ans,
        )
        res = await judge_client.call_judge(
            metric_id="J1",
            model=judge_client.settings.judge_primary_model,
            user_payload=_build_j1_payload(sample_q, t, None),
            use_cache=False,
        )
        passed = predicate(res.score)
        if not passed:
            all_passed = False
        results.append(
            {
                "case": name,
                "score": res.score,
                "discrete": res.discrete_score,
                "passed": passed,
                "error": res.error,
            }
        )

    return {"passed": all_passed, "model": judge_client.settings.judge_primary_model, "cases": results}
