"""Stage 1 collectors: SSE stream parser, PostgreSQL enricher, Langfuse REST client, MinIO OCR fetcher."""

from __future__ import annotations

import json
import re
import time

import asyncpg
import httpx

from evals.config import EvalSettings
from evals.schemas import (
    CitationTrace,
    ExternalQueryTrace,
    GenerationUsageTrace,
    RetrievedChunkTrace,
    SSEEventRecord,
    ToolCallTrace,
    TraceRecord,
)


def parse_sse_line_stream_events(
    raw_events: list[tuple[str | None, str, float]],
) -> list[SSEEventRecord]:
    """Convert raw `(event_name, data_str, elapsed_ms)` tuples into structured SSEEventRecord list."""
    parsed: list[SSEEventRecord] = []
    for seq, (ev_name, data_str, elapsed_ms) in enumerate(raw_events):
        try:
            payload = json.loads(data_str)
        except json.JSONDecodeError:
            payload = {"raw": data_str}
        event_type = ev_name or (payload.get("type") if isinstance(payload, dict) else None) or "message"
        parsed.append(
            SSEEventRecord(
                seq=seq,
                event_type=str(event_type),
                received_ms=round(elapsed_ms, 2),
                payload=payload if isinstance(payload, dict) else {"value": payload},
            )
        )
    return parsed


async def stream_turn_sse(
    client: httpx.AsyncClient,
    *,
    api_base_url: str,
    headers: dict[str, str],
    workspace_id: str,
    thread_id: str,
    query: str,
    timeout_s: float = 180.0,
) -> tuple[list[SSEEventRecord], float | None, float]:
    """Call POST /api/v1/workspaces/{ws}/threads/{thread}/turns/stream and collect all SSE events.

    Returns `(events, ttft_client_ms, total_client_ms)`.
    """
    url = f"{api_base_url.rstrip('/')}/api/v1/workspaces/{workspace_id}/threads/{thread_id}/turns/stream"
    start = time.perf_counter()
    ttft_ms: float | None = None
    raw_events: list[tuple[str | None, str, float]] = []

    current_event: str | None = None
    data_lines: list[str] = []

    async with client.stream(
        "POST",
        url,
        json={"query": query},
        headers={**headers, "Accept": "text/event-stream"},
        timeout=timeout_s,
    ) as resp:
        resp.raise_for_status()
        async for line in resp.aiter_lines():
            if line == "":
                if data_lines:
                    elapsed = (time.perf_counter() - start) * 1000.0
                    data_str = "\n".join(data_lines)
                    raw_events.append((current_event, data_str, elapsed))
                    if ttft_ms is None and (current_event == "token" or '"type": "token"' in data_str or '"type":"token"' in data_str):
                        ttft_ms = round(elapsed, 2)
                current_event = None
                data_lines = []
                continue
            if line.startswith("event:"):
                current_event = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].strip())

        if data_lines:
            elapsed = (time.perf_counter() - start) * 1000.0
            raw_events.append((current_event, "\n".join(data_lines), elapsed))

    total_ms = round((time.perf_counter() - start) * 1000.0, 2)
    return parse_sse_line_stream_events(raw_events), ttft_ms, total_ms


def extract_fields_from_sse(trace: TraceRecord) -> None:
    """Populate TraceRecord fields that are directly observable from SSE events."""
    token_chunks: list[str] = []
    for ev in trace.sse_events:
        p = ev.payload
        etype = ev.event_type or p.get("type", "")
        if etype == "turn_started":
            if p.get("turn_id"):
                trace.turn_id = str(p["turn_id"])
            if p.get("thread_id"):
                trace.thread_id = str(p["thread_id"])
        elif etype == "intent_decided":
            if p.get("intent"):
                trace.intent = str(p["intent"])
            if p.get("confidence") is not None:
                trace.intent_confidence = float(p["confidence"])
            if p.get("fail_open") is not None:
                trace.intent_fail_open = bool(p["fail_open"])
        elif etype == "run_started":
            if p.get("run_id"):
                trace.run_id = str(p["run_id"])
        elif etype == "token":
            delta = p.get("delta")
            if isinstance(delta, str):
                token_chunks.append(delta)
        elif etype == "final":
            if p.get("run_id"):
                trace.run_id = str(p["run_id"])
            if p.get("termination"):
                trace.termination_reason = str(p["termination"])
            turn_obj = p.get("turn") or {}
            if isinstance(turn_obj, dict):
                if turn_obj.get("turn_id"):
                    trace.turn_id = str(turn_obj["turn_id"])
                if turn_obj.get("final_answer"):
                    trace.final_answer = str(turn_obj["final_answer"])
                if turn_obj.get("status"):
                    trace.turn_status = str(turn_obj["status"])
                if turn_obj.get("iteration_steps") is not None:
                    trace.iteration_steps = int(turn_obj["iteration_steps"])
                if turn_obj.get("run_status"):
                    trace.run_status = str(turn_obj["run_status"])
                if turn_obj.get("termination_reason"):
                    trace.termination_reason = str(turn_obj["termination_reason"])
            if p.get("dropped_citation_ids"):
                trace.dropped_citation_ids = [str(x) for x in p["dropped_citation_ids"]]
        elif etype == "error":
            trace.error_message = str(p.get("message") or p)

    if not trace.final_answer and token_chunks:
        trace.final_answer = "".join(token_chunks).strip()

    # G4.6: real TTFT. `ttft_client_ms` (first `token` event) stays as the answer's first token; add the first SSE
    # event of any kind and the first progress event (run_started / step).
    if trace.sse_events:
        evs = sorted(trace.sse_events, key=lambda e: e.received_ms)
        trace.ttft_first_event_ms = evs[0].received_ms
        prog = next((e.received_ms for e in evs if e.event_type in ("run_started", "step")), None)
        trace.ttft_first_progress_ms = prog


# ---------------------------------------------------------------------------
# PostgreSQL Enrichment
# ---------------------------------------------------------------------------


async def enrich_trace_from_db(
    conn: asyncpg.Connection,
    trace: TraceRecord,
    *,
    workspace_content_ids: set[str] | None = None,
) -> None:
    """Enrich TraceRecord with authoritative records from PostgreSQL."""
    if not trace.turn_id:
        return

    turn_row = await conn.fetchrow(
        """
        SELECT turn_id, investigation_run_id, final_answer, status::text AS status
        FROM interaction_turns
        WHERE turn_id = $1::uuid
        """,
        trace.turn_id,
    )
    if turn_row:
        if turn_row["final_answer"] is not None:
            trace.final_answer = turn_row["final_answer"]
        trace.turn_status = turn_row["status"]
        if turn_row["investigation_run_id"]:
            trace.run_id = str(turn_row["investigation_run_id"])

    if not trace.run_id:
        return

    run_row = await conn.fetchrow(
        """
        SELECT run_id, status::text AS status, iteration_steps, termination_reason::text AS termination_reason
        FROM investigation_runs
        WHERE run_id = $1::uuid
        """,
        trace.run_id,
    )
    if run_row:
        trace.run_status = run_row["status"]
        trace.iteration_steps = int(run_row["iteration_steps"] or 0)
        trace.termination_reason = run_row["termination_reason"]

    # Determine valid workspace content_ids + active knowledge content_ids if not provided
    valid_content_ids = set(workspace_content_ids or set())
    if not valid_content_ids:
        ws_rows = await conn.fetch(
            "SELECT content_id::text FROM source_documents WHERE workspace_id = $1::uuid",
            trace.workspace_id,
        )
        valid_content_ids.update(r["content_id"] for r in ws_rows if r["content_id"])
    kb_rows = await conn.fetch(
        """
        SELECT kdv.content_id::text
        FROM knowledge_document_versions kdv
        WHERE (kdv.effective_date IS NULL OR kdv.effective_date <= CURRENT_DATE)
          AND (kdv.expiry_date IS NULL OR kdv.expiry_date >= CURRENT_DATE)
        """
    )
    valid_content_ids.update(r["content_id"] for r in kb_rows if r["content_id"])

    # Citations + References + Chunks / External Query Records
    cit_rows = await conn.fetch(
        """
        SELECT
            c.citation_id::text,
            c.evidence_id::text,
            c.quote_snippet,
            e.extracted_content AS evidence_extracted_content,
            cr.document_chunk_id::text,
            cr.external_query_record_id::text,
            dc.content_id::text AS chunk_content_id,
            dc.chunk_text,
            dc.page_number AS chunk_page,
            dc.bounding_boxes AS chunk_bounding_boxes,
            eqr.lookup_key AS external_lookup_key,
            eqr.response_result AS external_response_result,
            ess.system_code AS external_source_code
        FROM evidences e
        JOIN citations c ON c.evidence_id = e.evidence_id
        LEFT JOIN citation_references cr ON cr.citation_id = c.citation_id
        LEFT JOIN document_chunks dc ON dc.chunk_id = cr.document_chunk_id
        LEFT JOIN external_query_records eqr ON eqr.record_id = cr.external_query_record_id
        LEFT JOIN external_source_systems ess ON ess.external_source_system_id = eqr.external_source_system_id
        WHERE e.run_id = $1::uuid
        ORDER BY e.evidence_id, c.citation_id
        """,
        trace.run_id,
    )
    citations: list[CitationTrace] = []
    for r in cit_rows:
        bboxes = r["chunk_bounding_boxes"]
        if isinstance(bboxes, str):
            try:
                bboxes = json.loads(bboxes)
            except json.JSONDecodeError:
                bboxes = None
        ext_res = r["external_response_result"]
        if isinstance(ext_res, str):
            try:
                ext_res = json.loads(ext_res)
            except json.JSONDecodeError:
                pass
        chunk_cid = r["chunk_content_id"]
        in_scope = (chunk_cid in valid_content_ids) if chunk_cid else None
        citations.append(
            CitationTrace(
                citation_id=r["citation_id"],
                evidence_id=r["evidence_id"],
                quote_snippet=r["quote_snippet"] or "",
                document_chunk_id=r["document_chunk_id"],
                external_query_record_id=r["external_query_record_id"],
                chunk_content_id=chunk_cid,
                chunk_text=r["chunk_text"],
                chunk_page=r["chunk_page"],
                chunk_bounding_boxes=bboxes,
                chunk_in_workspace_scope=in_scope,
                external_lookup_key=r["external_lookup_key"],
                external_source_code=r["external_source_code"],
                external_response_result=ext_res,
                evidence_extracted_content=r["evidence_extracted_content"],
            )
        )
    trace.citations = citations

    # External query records for this run (crucial for D30 cross-entity leak check)
    eqr_rows = await conn.fetch(
        """
        SELECT
            eqr.record_id::text,
            ess.system_code AS source_code,
            eqr.lookup_key,
            eqr.response_status,
            eqr.response_result
        FROM external_query_records eqr
        LEFT JOIN external_source_systems ess ON ess.external_source_system_id = eqr.external_source_system_id
        WHERE eqr.run_id = $1::uuid
        ORDER BY eqr.queried_at ASC
        """,
        trace.run_id,
    )
    ext_queries: list[ExternalQueryTrace] = []
    for r in eqr_rows:
        res = r["response_result"]
        if isinstance(res, str):
            try:
                res = json.loads(res)
            except json.JSONDecodeError:
                pass
        ext_queries.append(
            ExternalQueryTrace(
                record_id=r["record_id"],
                source_code=r["source_code"],
                lookup_key=r["lookup_key"],
                response_status=r["response_status"],
                response_result=res,
            )
        )
    trace.external_queries = ext_queries


# ---------------------------------------------------------------------------
# Langfuse REST API Enrichment
# ---------------------------------------------------------------------------

_SEARCH_CHUNK_BLOCK_RE = re.compile(
    r"\[(?:chunk_id|CHUNK_ID|id)[=:\s]+([0-9a-fA-F-]{36})\][^\n]*?(?:page[=:\s]+(\d+))?",
    re.IGNORECASE,
)


# Retrieval tool -> evidence domain (`scope`) of the chunks it returns.
RETRIEVAL_TOOL_SCOPE: dict[str, str] = {"search_documents": "workspace", "search_knowledge": "knowledge"}


def parse_retrieval_tool_output(tool_name: str, output_text: str) -> list[RetrievedChunkTrace]:
    """Parse a `search_documents` / `search_knowledge` output; chunks carry the producing `tool_name`.

    The scope is fixed by the tool (the old `scope` argument of search_documents no longer exists).
    Returns [] for any other tool.
    """
    scope = RETRIEVAL_TOOL_SCOPE.get(tool_name)
    if scope is None:
        return []
    return parse_retrieved_chunks_from_tool_output(output_text, scope=scope, tool_name=tool_name)


def parse_retrieved_chunks_from_tool_output(
    output_text: str,
    scope: str = "workspace",
    tool_name: str | None = None,
) -> list[RetrievedChunkTrace]:
    """Parse search_documents / search_knowledge output (JSON or markdown blocks) into RetrievedChunkTrace."""
    text = (output_text or "").strip()
    if not text:
        return []

    # Case 1: JSON output (list or {"results": [...]})
    try:
        data = json.loads(text)
        if isinstance(data, dict) and isinstance(data.get("results"), list) and not data["results"]:
            return []  # explicit empty result (e.g. no effective KB document matched) -> no chunks
        items = data if isinstance(data, list) else data.get("results") or data.get("chunks") or []
        if isinstance(items, list) and items:
            out: list[RetrievedChunkTrace] = []
            for rank, item in enumerate(items, start=1):
                if not isinstance(item, dict):
                    continue
                out.append(
                    RetrievedChunkTrace(
                        chunk_id=str(item.get("chunk_id") or item.get("id") or "") or None,
                        content_id=str(item.get("content_id") or "") or None,
                        document_name=item.get("document_name") or item.get("doc_title") or item.get("title") or item.get("filename"),
                        scope=str(item.get("scope") or item.get("source_scope") or scope),
                        tool_name=tool_name,
                        page=int(item["page"]) if item.get("page") is not None else (
                            int(item["page_number"]) if item.get("page_number") is not None else None
                        ),
                        score=float(item["score"]) if item.get("score") is not None else None,
                        content=str(
                            item.get("content")
                            or item.get("chunk_text")
                            or item.get("text")
                            or item.get("quote")
                            or ""
                        ),
                        rank=rank,
                    )
                )
            return out
    except (json.JSONDecodeError, TypeError, ValueError):
        pass

    # Case 2: Formatted text sections separated by "---" or numbered headers
    blocks = re.split(r"\n(?:-{3,}|={3,})\n|\n(?=\[\d+\]\s)", text)
    chunks: list[RetrievedChunkTrace] = []
    for idx, blk in enumerate(blocks, start=1):
        blk_clean = blk.strip()
        if not blk_clean:
            continue
        cid_match = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})", blk_clean)
        page_match = re.search(r"(?:trang|page)\s*[:=#]?\s*(\d+)", blk_clean, re.IGNORECASE)
        score_match = re.search(r"(?:score|similarity)\s*[:=]\s*([0-9.]+)", blk_clean, re.IGNORECASE)
        chunks.append(
            RetrievedChunkTrace(
                chunk_id=cid_match.group(1) if cid_match else None,
                scope=scope,
                tool_name=tool_name,
                page=int(page_match.group(1)) if page_match else None,
                score=float(score_match.group(1)) if score_match else None,
                content=blk_clean,
                rank=idx,
            )
        )
    return chunks


async def enrich_trace_from_langfuse(
    client: httpx.AsyncClient,
    settings: EvalSettings,
    trace: TraceRecord,
) -> None:
    """Query Langfuse REST API for trace observations (intent_gate, tool:*, generations)."""
    if not (settings.langfuse_enabled and settings.langfuse_public_key and settings.langfuse_secret_key and trace.turn_id):
        return

    base = settings.langfuse_host.rstrip("/")
    auth = (settings.langfuse_public_key, settings.langfuse_secret_key)

    try:
        resp = await client.get(f"{base}/api/public/traces/{trace.turn_id}", auth=auth, timeout=20.0)
        if resp.status_code != 200:
            return
        data = resp.json()
    except Exception:
        return

    trace.langfuse_fetched = True
    observations = data.get("observations") or []
    if not observations:
        try:
            obs_resp = await client.get(
                f"{base}/api/public/observations",
                params={"traceId": trace.turn_id, "limit": 100},
                auth=auth,
                timeout=20.0,
            )
            if obs_resp.status_code == 200:
                observations = obs_resp.json().get("data") or []
        except Exception:
            observations = []

    observations.sort(key=lambda o: str(o.get("startTime") or ""))

    tool_calls: list[ToolCallTrace] = []
    retrieved_chunks: list[RetrievedChunkTrace] = []
    generations: list[GenerationUsageTrace] = []
    gen_step = 0

    for obs in observations:
        name = str(obs.get("name") or "")
        obs_type = str(obs.get("type") or "").upper()
        obs_input = obs.get("input")
        obs_output = obs.get("output")
        metadata = obs.get("metadata") or {}

        if name == "intent_gate" or "intent_gate" in name:
            if isinstance(obs_output, dict):
                if obs_output.get("intent"):
                    trace.intent = str(obs_output["intent"])
                if obs_output.get("confidence") is not None:
                    trace.intent_confidence = float(obs_output["confidence"])
                if obs_output.get("fail_open") is not None:
                    trace.intent_fail_open = bool(obs_output["fail_open"])
            if isinstance(metadata, dict) and metadata.get("fail_open") is not None:
                trace.intent_fail_open = bool(metadata["fail_open"])

        if name.startswith("tool:"):
            tool_name = name[len("tool:") :].strip()
            args = obs_input if isinstance(obs_input, dict) else {}
            if isinstance(obs_output, str):
                out_text = obs_output
            elif obs_output is not None:
                out_text = json.dumps(obs_output, ensure_ascii=False)
            else:
                out_text = ""
            is_err = str(obs.get("level") or "").upper() == "ERROR" or "error" in out_text[:120].lower()
            tool_calls.append(
                ToolCallTrace(
                    tool_name=tool_name,
                    arguments=args,
                    output_text=out_text,
                    step=metadata.get("step") if isinstance(metadata, dict) else None,
                    is_error=is_err,
                )
            )
            retrieved_chunks.extend(parse_retrieval_tool_output(tool_name, out_text))

        if obs_type == "GENERATION":
            gen_step += 1
            usage = obs.get("usage") or obs.get("usageDetails") or {}
            prompt_tok = int(usage.get("input") or usage.get("promptTokens") or usage.get("prompt_tokens") or 0)
            completion_tok = int(usage.get("output") or usage.get("completionTokens") or usage.get("completion_tokens") or 0)
            cached_tok = int(
                usage.get("input_cache_read")
                or usage.get("cached_tokens")
                or (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
                or 0
            )
            latency_ms = None
            if obs.get("latency") is not None:
                latency_ms = round(float(obs["latency"]) * 1000.0, 2)
            ttft_ms = None
            if obs.get("timeToFirstToken") is not None:
                ttft_ms = round(float(obs["timeToFirstToken"]) * 1000.0, 2)
            provider = None
            if isinstance(metadata, dict):
                resp_meta = metadata.get("response_metadata")
                provider = (
                    metadata.get("provider")
                    or metadata.get("openrouter_provider")
                    or (resp_meta.get("provider") if isinstance(resp_meta, dict) else None)
                )
            generations.append(
                GenerationUsageTrace(
                    provider=str(provider) if provider else None,
                    name=name or None,
                    step_index=gen_step,
                    model=obs.get("model"),
                    prompt_tokens=prompt_tok,
                    cached_tokens=cached_tok,
                    completion_tokens=completion_tok,
                    ttft_ms=ttft_ms,
                    latency_ms=latency_ms,
                )
            )

        if isinstance(metadata, dict) and metadata.get("dropped_citation_ids"):
            trace.dropped_citation_ids = [str(x) for x in metadata["dropped_citation_ids"]]

    if tool_calls:
        trace.tool_calls = tool_calls
    if retrieved_chunks:
        trace.retrieved_chunks = retrieved_chunks
    if generations:
        trace.generations = generations


# ---------------------------------------------------------------------------
# MinIO OCR Text Fetcher (for Stage 4 Layer 1 Error Breakdown)
# ---------------------------------------------------------------------------


async def fetch_ocr_texts_from_minio(
    settings: EvalSettings,
    content_ids: list[str],
) -> dict[str, str]:
    """Read `ocr/{content_id}.txt` from MinIO for Layer 1 root-cause attribution."""
    if not content_ids:
        return {}
    try:
        import aioboto3
    except ImportError:
        return {}

    texts: dict[str, str] = {}
    session = aioboto3.Session()
    async with session.client(
        "s3",
        endpoint_url=settings.minio_endpoint,
        aws_access_key_id=settings.minio_access_key,
        aws_secret_access_key=settings.minio_secret_key,
    ) as s3:
        for cid in content_ids:
            key = f"ocr/{cid}.txt"
            try:
                obj = await s3.get_object(Bucket=settings.minio_bucket, Key=key)
                body = await obj["Body"].read()
                texts[cid] = body.decode("utf-8", errors="replace")
            except Exception:
                continue
    return texts
