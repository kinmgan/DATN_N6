"""Stage 1 Runner: executes golden questions against the live backend API and writes Trace Records."""

from __future__ import annotations

import asyncio
import json
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import asyncpg
import httpx

from evals import RUBRIC_VERSION, SCORER_VERSION, __version__
from evals.collect import (
    enrich_trace_from_db,
    enrich_trace_from_langfuse,
    extract_fields_from_sse,
    stream_turn_sse,
)
from evals.config import EvalSettings
from evals.schemas import GoldenDataset, GoldenQuestion, TraceRecord


REPO_ROOT = Path(__file__).resolve().parent.parent
# D6: thinking models need room; below this the run is not comparable with the plan.
MIN_MAX_TOKENS = 4096
TOKEN_REFRESH_SECONDS = 25 * 60
PROMPTS_FILE = REPO_ROOT / "backend" / "app" / "modules" / "investigation" / "agent" / "prompts.py"


def _git(*args: str) -> str | None:
    try:
        return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL, text=True, cwd=REPO_ROOT).strip()
    except Exception:
        return None


def _sha256_file(path: Path) -> str | None:
    import hashlib

    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _system_prompt_sha256() -> str | None:
    """Hash of the agent SYSTEM_PROMPT text (read-only import of backend code; falls back to the prompts file)."""
    import hashlib
    import sys

    try:
        backend = str(REPO_ROOT / "backend")
        if backend not in sys.path:
            sys.path.insert(0, backend)
        from app.modules.investigation.agent.prompts import SYSTEM_PROMPT  # type: ignore[import-not-found]

        return hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest()
    except Exception:
        return _sha256_file(PROMPTS_FILE)


async def fetch_openrouter_pricing(client: httpx.AsyncClient, base_url: str, models: list[str]) -> dict[str, Any]:
    """USD per 1M tokens for `models` from the public OpenRouter `/models` listing, recorded into the manifest.

    Returns {"source", "fetched_at", "models": {model: {...}}}; models that cannot be priced are omitted
    (cost then stays N/A rather than guessed). Override with env EVAL_PRICE_PROMPT_PER_MTOK /
    EVAL_PRICE_COMPLETION_PER_MTOK for a self-hosted model.
    """
    import os

    out: dict[str, Any] = {"source": None, "fetched_at": datetime.now(UTC).isoformat(), "models": {}}
    env_in, env_out = os.getenv("EVAL_PRICE_PROMPT_PER_MTOK"), os.getenv("EVAL_PRICE_COMPLETION_PER_MTOK")
    if env_in and env_out:
        out["source"] = "env"
        for m in models:
            out["models"][m] = {"prompt_per_mtok": float(env_in), "completion_per_mtok": float(env_out)}
        return out
    try:
        resp = await client.get(f"{base_url.rstrip('/')}/models", timeout=20.0)
        resp.raise_for_status()
        out["source"] = f"{base_url.rstrip('/')}/models"
        listing = {m.get("id"): m.get("pricing") or {} for m in resp.json().get("data", [])}
        for m in models:
            pr = listing.get(m)
            if not pr or pr.get("prompt") is None or pr.get("completion") is None:
                continue
            entry: dict[str, Any] = {
                "prompt_per_mtok": float(pr["prompt"]) * 1e6,
                "completion_per_mtok": float(pr["completion"]) * 1e6,
            }
            if pr.get("input_cache_read") not in (None, "", "0"):
                entry["cached_prompt_per_mtok"] = float(pr["input_cache_read"]) * 1e6
            out["models"][m] = entry
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def _get_git_commit() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out.strip()
    except Exception:
        return "unknown"


async def login_jwt(
    client: httpx.AsyncClient,
    api_base_url: str,
    username: str,
    password: str,
) -> str:
    """Authenticate via POST /api/v1/auth/login (no auth bypass)."""
    if not username or not password:
        raise ValueError(
            "EVAL_USERNAME and EVAL_PASSWORD are required to authenticate against /api/v1/auth/login."
        )
    url = f"{api_base_url.rstrip('/')}/api/v1/auth/login"
    resp = await client.post(url, json={"username": username, "password": password}, timeout=30.0)
    resp.raise_for_status()
    token = resp.json().get("access_token")
    if not token:
        raise RuntimeError("Login succeeded but response did not include access_token.")
    return str(token)


async def create_thread(
    client: httpx.AsyncClient,
    api_base_url: str,
    headers: dict[str, str],
    workspace_id: str,
    title: str,
) -> str:
    url = f"{api_base_url.rstrip('/')}/api/v1/workspaces/{workspace_id}/threads"
    resp = await client.post(url, json={"title": title[:200]}, headers=headers, timeout=30.0)
    resp.raise_for_status()
    return str(resp.json()["thread_id"])


async def run_single_question(
    client: httpx.AsyncClient,
    settings: EvalSettings,
    headers: dict[str, str],
    workspace_id: str,
    question: GoldenQuestion,
    run_idx: int,
    *,
    db_conn: asyncpg.Connection | None = None,
    workspace_content_ids: set[str] | None = None,
    langfuse_delay_s: float = 1.5,
) -> TraceRecord:
    """Run one (question, run_idx) in a fresh thread and collect full TraceRecord."""
    started_at = datetime.now(UTC).isoformat()
    trace = TraceRecord(
        question_id=question.id,
        group=question.group,
        run_idx=run_idx,
        question=question.question,
        workspace_id=workspace_id,
        started_at=started_at,
    )

    try:
        thread_title = f"[EVAL] {question.id} (run {run_idx + 1})"
        thread_id = await create_thread(
            client, settings.eval_api_base_url, headers, workspace_id, thread_title
        )
        trace.thread_id = thread_id

        events, ttft_ms, total_ms = await stream_turn_sse(
            client,
            api_base_url=settings.eval_api_base_url,
            headers=headers,
            workspace_id=workspace_id,
            thread_id=thread_id,
            query=question.question,
            timeout_s=settings.eval_request_timeout_s,
        )
        trace.sse_events = events
        trace.ttft_client_ms = ttft_ms
        trace.total_client_ms = total_ms
        extract_fields_from_sse(trace)
    except Exception as exc:
        trace.error_message = f"{type(exc).__name__}: {exc}"

    trace.completed_at = datetime.now(UTC).isoformat()

    if db_conn is not None and trace.turn_id:
        try:
            await enrich_trace_from_db(
                db_conn, trace, workspace_content_ids=workspace_content_ids
            )
        except Exception as exc:
            trace.error_message = (
                f"{trace.error_message}; DB enrich error: {exc}"
                if trace.error_message
                else f"DB enrich error: {exc}"
            )

    if settings.langfuse_enabled and trace.turn_id:
        if langfuse_delay_s > 0:
            await asyncio.sleep(langfuse_delay_s)
        await enrich_trace_from_langfuse(client, settings, trace)

    return trace


async def build_manifest(
    dataset: GoldenDataset,
    settings: EvalSettings,
    questions: list[GoldenQuestion],
    *,
    tag: str,
    repeats: int,
    note: str | None = None,
) -> dict[str, Any]:
    """Configuration snapshot shared by the agent run and the baselines (so `compare` reads both alike)."""
    manifest: dict[str, Any] = {
        "run_tag": tag,
        "note": note or "",
        "framework_version": __version__,
        "rubric_version": RUBRIC_VERSION,
        "dataset_version": dataset.dataset_version,
        "git_commit": _get_git_commit(),
        "git_commit_full": _git("rev-parse", "HEAD"),
        "git_dirty": bool(_git("status", "--porcelain", "--", "backend", "evals/golden/golden_set.json")),
        "system_prompt_sha256": _system_prompt_sha256(),
        "system_prompt_source": str(PROMPTS_FILE.relative_to(REPO_ROOT)),
        "golden_sha256": _sha256_file(settings.golden_path),
        "scorer_version": SCORER_VERSION,
        "created_at": datetime.now(UTC).isoformat(),
        "workspace_id": dataset.workspace_ref.workspace_id,
        "company_name": dataset.workspace_ref.company_name,
        "agent_model": settings.llm_model,
        **settings.experiment_snapshot(),
        "repeats": repeats,
        "question_ids": [q.id for q in questions],
        "total_planned_runs": len(questions) * repeats,
    }
    mt = settings.llm_max_tokens
    if mt < MIN_MAX_TOKENS:
        manifest["warnings"] = [f"max_tokens={mt} < {MIN_MAX_TOKENS} (D6): thinking/long answers may be truncated"]
        print(f"[WARN] LLM_MAX_TOKENS={mt} < {MIN_MAX_TOKENS} (decision D6). Set it in the backend .env AND evals/.env before the real run.")
    manifest["max_tokens_meets_d6"] = mt >= MIN_MAX_TOKENS
    # Thinking mode is a backend setting; the manifest records what evals/.env says it is (must equal the backend's).
    manifest["enable_thinking_explicit"] = settings.llm_enable_thinking is not None
    try:
        async with httpx.AsyncClient() as pc:
            manifest["pricing"] = await fetch_openrouter_pricing(pc, settings.llm_base_url, [settings.llm_model])
    except Exception as exc:
        manifest["pricing"] = {"error": f"{type(exc).__name__}: {exc}", "models": {}}
    return manifest


async def run_evaluation_suite(
    dataset: GoldenDataset,
    settings: EvalSettings,
    *,
    repeats: int = 3,
    question_ids: list[str] | None = None,
    run_tag: str | None = None,
    note: str | None = None,
    skip_db: bool = False,
) -> Path:
    """Execute selected questions × repeats and write `traces.jsonl` + `manifest.json`."""
    questions = dataset.questions
    if question_ids:
        wanted = set(question_ids)
        questions = [q for q in questions if q.id in wanted]
        if not questions:
            raise ValueError(f"No questions matched IDs: {sorted(wanted)}")

    tag = run_tag or datetime.now(UTC).strftime("run_%Y%m%d_%H%M%S")
    out_dir = settings.runs_dir / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    traces_path = out_dir / "traces.jsonl"
    manifest_path = out_dir / "manifest.json"

    manifest = await build_manifest(dataset, settings, questions, tag=tag, repeats=repeats, note=note)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    db_conn: asyncpg.Connection | None = None
    if not skip_db:
        try:
            db_conn = await asyncpg.connect(settings.asyncpg_dsn, timeout=10.0)
        except Exception as exc:
            print(f"[WARN] Could not connect to PostgreSQL ({exc}); proceeding without DB enrichment.")

    workspace_content_ids = set(dataset.workspace_ref.content_ids)

    try:
        async with httpx.AsyncClient() as client:
            token = await login_jwt(
                client,
                settings.eval_api_base_url,
                settings.eval_username,
                settings.eval_password,
            )
            headers = {"Authorization": f"Bearer {token}"}
            token_obtained_at = time.monotonic()

            total = len(questions) * repeats
            done = 0
            with traces_path.open("w", encoding="utf-8") as fh:
                for q in questions:
                    for run_idx in range(repeats):
                        # Access token lives ~60 min (backend access_token_expire_minutes); runs
                        # are longer, so re-login periodically to avoid 401 mid-run.
                        if time.monotonic() - token_obtained_at > TOKEN_REFRESH_SECONDS:
                            token = await login_jwt(
                                client,
                                settings.eval_api_base_url,
                                settings.eval_username,
                                settings.eval_password,
                            )
                            headers = {"Authorization": f"Bearer {token}"}
                            token_obtained_at = time.monotonic()
                        done += 1
                        print(f"[{done}/{total}] Running {q.id} (run {run_idx + 1}/{repeats})...")
                        trace = await run_single_question(
                            client,
                            settings,
                            headers,
                            dataset.workspace_ref.workspace_id,
                            q,
                            run_idx,
                            db_conn=db_conn,
                            workspace_content_ids=workspace_content_ids,
                        )
                        fh.write(trace.model_dump_json() + "\n")
                        fh.flush()
    finally:
        if db_conn is not None:
            await db_conn.close()

    # Providers that actually served the requests (only available when Langfuse metadata carries it).
    try:
        counts: dict[str, int] = {}
        n_gen = 0
        for line in traces_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            for g in json.loads(line).get("generations") or []:
                n_gen += 1
                key = g.get("provider") or "unknown"
                counts[key] = counts.get(key, 0) + 1
        manifest["providers_observed"] = counts
        manifest["generations_total"] = n_gen
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    except (OSError, json.JSONDecodeError):
        pass

    return out_dir
