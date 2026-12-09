"""Thử trích xuất theo field cho một section của trang thẩm định (đặc tả `ontap_baocao/c_t_t_nh_n_ng_workspace_audit_log_ocr.md`, mục 10).

Câu hỏi cần trả lời: một lượt điều tra của agent HIỆN TẠI có lấy đủ và đúng nhiều field qua nhiều kỳ không.

Cách làm (không sửa code backend):
- Ghép prompt từ danh sách field của section (giống cách hệ thống sẽ ghép khi sinh section).
- Gọi API thật như `python -m evals run` (đăng nhập JWT, tạo thread, stream turn).
- Agent hiện chưa có trường `fields` trong JSON đầu ra, nên prompt yêu cầu một bảng Markdown
  `| code | period | value | source |` ở cuối câu trả lời; script đọc bảng đó.
- Chấm từng ô (field × kỳ) với đáp án trong file spec: đúng, đúng nhưng làm tròn, nhầm kỳ, sai, thiếu.
- Kiểm tra thêm: số đó có nằm trong trích đoạn của nguồn [n] đã dẫn không.

Chạy từ thư mục gốc repo (cần backend đang chạy, EVAL_USERNAME/EVAL_PASSWORD trong evals/.env):

    .\\backend\\.venv\\Scripts\\python.exe -m evals.tools.extraction_probe --repeats 3
"""

from __future__ import annotations

import argparse
import asyncio
import io
import json
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from evals.collect import stream_turn_sse
from evals.config import get_eval_settings
from evals.runner import create_thread, login_jwt

REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND = str(REPO_ROOT / "backend")
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)
from app.modules.investigation.agent.quote_utils import (
    extract_numbers,
    number_in,
    parse_vn_number,
)

DEFAULT_SPEC = Path(__file__).with_name("extraction_probe_kqkd.json")
DEFAULT_OUT_DIR = REPO_ROOT / "evals" / "runs" / "extraction_probe"

_TABLE_ROW_RE = re.compile(r"^\s*\|(.+)\|\s*$")
_CITE_RE = re.compile(r"\[(\d+)\]")

# Kết quả chấm một ô
CORRECT = "đúng"
ROUNDED = "đúng, làm tròn"
WRONG_PERIOD = "nhầm kỳ"
WRONG = "sai"
MISSING = "thiếu"


# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------


def build_prompt(spec: dict[str, Any]) -> str:
    periods = ", ".join(spec["periods"])
    lines = [
        f'Hãy điều tra phần "{spec["section"]}" trong hồ sơ của {spec["company"]}.',
        f"Lấy đúng các chỉ tiêu dưới đây cho từng kỳ có trong báo cáo tài chính của hồ sơ, trong các kỳ: {periods}.",
    ]
    if spec.get("instruction"):
        lines.append(spec["instruction"])
    lines.append("")
    for f in spec["fields"]:
        lines.append(f'- {f["code"]}: {f["name"]} ({f["data_type"]}). Gợi ý: {f["hint"]}.')
    lines += [
        "",
        "Yêu cầu trình bày:",
        "- Viết 2-3 câu nhận xét xu hướng.",
        "- Cuối câu trả lời thêm MỘT bảng Markdown đúng 4 cột: | code | period | value | source |.",
        "- Mỗi dòng là một chỉ tiêu ở một kỳ. Cột code dùng đúng mã ở trên.",
        f"- Cột period chỉ dùng một trong: {periods} (2025-6T nghĩa là 6 tháng đầu năm 2025).",
        (
            "- Cột value ghi đầy đủ chữ số, đơn vị đồng, dấu chấm phân cách nghìn (ví dụ 3.631.039.418.696). "
            "Không tìm thấy thì ghi null, không ước lượng."
        ),
        "- Cột source ghi ký hiệu trích dẫn [n] của nguồn chứa đúng con số đó.",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Đọc kết quả
# ---------------------------------------------------------------------------


def normalize_period(raw: str, allowed: list[str]) -> str | None:
    s = raw.strip().lower().replace(" ", "")
    if s in (p.lower() for p in allowed):
        return next(p for p in allowed if p.lower() == s)
    year = re.search(r"(20\d{2})", s)
    if not year:
        return None
    y = year.group(1)
    half = any(k in s for k in ("6t", "6th", "h1", "06/", "30/06", "6tháng", "giữaniên"))
    cand = f"{y}-6T" if half else y
    return cand if cand in allowed else None


def parse_table(final_answer: str, allowed_periods: list[str]) -> tuple[list[dict[str, Any]], int]:
    """Đọc các dòng `| code | period | value | source |`. Trả (các ô, số dòng không đọc được)."""
    cells: list[dict[str, Any]] = []
    bad = 0
    for line in (final_answer or "").splitlines():
        m = _TABLE_ROW_RE.match(line)
        if not m:
            continue
        cols = [c.strip() for c in m.group(1).split("|")]
        if len(cols) < 3 or set(cols[0]) <= set("-: ") or cols[0].lower() == "code":
            continue
        code = cols[0].strip("` ")
        period = normalize_period(cols[1], allowed_periods)
        raw_value = cols[2]
        source = cols[3] if len(cols) > 3 else ""
        if period is None:
            bad += 1
            continue
        value: float | None
        if raw_value.lower() in ("null", "", "-", "không có", "n/a"):
            value = None
        else:
            value = parse_vn_number(raw_value.split()[0])
            if value is None:
                bad += 1
                continue
            if "tỷ" in raw_value.lower():
                value *= 1e9
            elif "triệu" in raw_value.lower():
                value *= 1e6
        cells.append(
            {
                "code": code,
                "period": period,
                "raw_value": raw_value,
                "value": value,
                "sources": [int(n) for n in _CITE_RE.findall(source)],
            }
        )
    return cells, bad


def numbered_sources(evidences: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    """Đánh số [n] giống `build_numbered_sources` ở backend (theo thứ tự evidence, citation; bỏ trùng nguồn)."""
    seen: dict[str, int] = {}
    out: dict[int, dict[str, Any]] = {}
    for ev in evidences:
        for cit in ev.get("citations") or []:
            if cit.get("external_query_record_id"):
                key = f"E:{str(cit['external_query_record_id']).lower()}"
            elif cit.get("chunk_id"):
                key = f"D:{str(cit['chunk_id']).lower()}"
            else:
                continue
            if key not in seen:
                seen[key] = len(seen) + 1
                out[seen[key]] = {"quotes": [], "doc_title": cit.get("doc_title"), "page": cit.get("page_number")}
            out[seen[key]]["quotes"].append(cit.get("quote_snippet") or "")
    return out


# ---------------------------------------------------------------------------
# Chấm
# ---------------------------------------------------------------------------


def grade_run(spec: dict[str, Any], cells: list[dict[str, Any]], sources: dict[int, dict[str, Any]]) -> dict[str, Any]:
    by_key = {(c["code"], c["period"]): c for c in cells}
    known_codes = {f["code"] for f in spec["fields"]}
    rows: list[dict[str, Any]] = []
    for f in spec["fields"]:
        for period, truth in f["truth"].items():
            cell = by_key.get((f["code"], period))
            got = cell["value"] if cell else None
            if got is None:
                verdict = MISSING
            elif got == truth:
                verdict = CORRECT
            elif number_in(got, [truth], rel_tol=0.001):
                verdict = ROUNDED
            elif any(got == v or number_in(got, [v], rel_tol=0.001) for p, v in f["truth"].items() if p != period):
                verdict = WRONG_PERIOD
            else:
                verdict = WRONG
            source_ok: bool | None = None
            if cell and got is not None and cell["sources"]:
                quotes = [q for n in cell["sources"] for q in sources.get(n, {}).get("quotes", [])]
                source_ok = any(number_in(got, extract_numbers(q), rel_tol=1e-9) for q in quotes)
            rows.append(
                {
                    "code": f["code"],
                    "period": period,
                    "truth": truth,
                    "got": cell["raw_value"] if cell else None,
                    "verdict": verdict,
                    "cited": bool(cell and cell["sources"]),
                    "source_contains_value": source_ok,
                }
            )
    truth_keys = {(f["code"], p) for f in spec["fields"] for p in f["truth"]}
    extras = [
        {"code": c["code"], "period": c["period"], "got": c["raw_value"]}
        for c in cells
        if (c["code"], c["period"]) not in truth_keys and c["value"] is not None
    ]
    unknown_codes = sorted({c["code"] for c in cells} - known_codes)
    return {"cells": rows, "extras_not_scored": extras, "unknown_codes": unknown_codes}


def summarize(graded: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    cited = src_ok = src_checked = 0
    for g in graded:
        for row in g["cells"]:
            counts[row["verdict"]] = counts.get(row["verdict"], 0) + 1
            if row["verdict"] != MISSING:
                cited += row["cited"]
            if row["source_contains_value"] is not None:
                src_checked += 1
                src_ok += row["source_contains_value"]
    total = sum(counts.values())
    return {
        "total_cells": total,
        "counts": counts,
        "correct_rate": round((counts.get(CORRECT, 0) + counts.get(ROUNDED, 0)) / total, 3) if total else None,
        "answered_with_citation": cited,
        "source_checked": src_checked,
        "source_contains_value": src_ok,
    }


# ---------------------------------------------------------------------------
# Chạy
# ---------------------------------------------------------------------------


async def run_once(client: httpx.AsyncClient, settings: Any, headers: dict[str, str], spec: dict[str, Any], prompt: str, idx: int) -> dict[str, Any]:
    ws = spec["workspace_id"]
    record: dict[str, Any] = {"run_idx": idx}
    t0 = time.perf_counter()
    try:
        thread_id = await create_thread(client, settings.eval_api_base_url, headers, ws, f"[PROBE] {spec['section']} #{idx + 1}")
        events, _ttft, total_ms = await stream_turn_sse(
            client,
            api_base_url=settings.eval_api_base_url,
            headers=headers,
            workspace_id=ws,
            thread_id=thread_id,
            query=prompt,
            timeout_s=max(settings.eval_request_timeout_s, 600.0),
        )
    except Exception as exc:  # noqa: BLE001 - ghi lỗi vào báo cáo, chạy tiếp lượt sau
        record["error"] = f"{type(exc).__name__}: {exc}"
        record["total_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
        return record

    record["total_ms"] = total_ms
    final = next((e.payload for e in reversed(events) if (e.event_type or e.payload.get("type")) == "final"), None)
    errors = [e.payload for e in events if (e.event_type or e.payload.get("type")) == "error"]
    if errors:
        record["error"] = json.dumps(errors[-1], ensure_ascii=False)[:500]
    turn = (final or {}).get("turn") or {}
    record.update(
        thread_id=thread_id,
        turn_id=turn.get("turn_id"),
        status=turn.get("status"),
        termination_reason=turn.get("termination_reason"),
        iteration_steps=turn.get("iteration_steps"),
        final_answer=turn.get("final_answer") or "",
    )
    cells, bad_rows = parse_table(record["final_answer"], spec["periods"])
    sources = numbered_sources(turn.get("evidences") or [])
    record["sources"] = {
        n: {"doc_title": s["doc_title"], "page": s["page"], "quotes": s["quotes"]} for n, s in sources.items()
    }
    record["table_rows"] = len(cells)
    record["unparsed_rows"] = bad_rows
    record["grading"] = grade_run(spec, cells, sources)
    return record


async def run_once_appraisal(client: httpx.AsyncClient, settings: Any, headers: dict[str, str], spec: dict[str, Any], idx: int) -> dict[str, Any]:
    """Sinh section qua API thẩm định rồi đọc kết quả từ `GET /appraisal/pages/{id}` (không đọc bảng trong chat)."""
    base = f"{settings.eval_api_base_url.rstrip('/')}/api/v1/workspaces/{spec['workspace_id']}/appraisal"
    record: dict[str, Any] = {"run_idx": idx}
    t0 = time.perf_counter()
    titles = {t.strip().lower() for t in spec.get("sections") or [spec["section"]]}
    try:
        pages = (await client.get(f"{base}/pages", headers=headers, timeout=60.0)).raise_for_status().json()
        targets: dict[str, tuple[str, str | None]] = {}  # section_id -> (page_id, generation_id trước khi sinh)
        for pg in pages:
            detail = (await client.get(f"{base}/pages/{pg['page_id']}", headers=headers, timeout=60.0)).raise_for_status().json()
            for sec in detail["sections"].values():
                if sec["title"].strip().lower() in titles:
                    targets[sec["section_id"]] = (pg["page_id"], (sec.get("generation") or {}).get("generation_id"))
        if len(targets) != len(titles):
            raise RuntimeError(f"Chỉ thấy {len(targets)}/{len(titles)} section {sorted(titles)} trong trang thẩm định")
        for section_id in targets:
            (await client.post(f"{base}/sections/{section_id}/generate", json={}, headers=headers, timeout=60.0)).raise_for_status()
        deadline = time.perf_counter() + max(settings.eval_request_timeout_s, 3600.0)
        sections: list[dict[str, Any]] = []
        while True:
            await asyncio.sleep(5.0)
            sections = []
            for section_id, (page_id, _previous) in targets.items():
                detail = (await client.get(f"{base}/pages/{page_id}", headers=headers, timeout=60.0)).raise_for_status().json()
                sections.append(detail["sections"][section_id])
            finished = all(
                sec["status"] in ("DONE", "FAILED") and (sec.get("generation") or {}).get("generation_id") != targets[sec["section_id"]][1]
                or (sec["status"] == "FAILED" and targets[sec["section_id"]][1] is None)
                for sec in sections
            )
            if finished:
                break
            if time.perf_counter() > deadline:
                raise TimeoutError("Quá hạn chờ sinh section")
    except Exception as exc:  # noqa: BLE001 - ghi lỗi vào báo cáo, chạy tiếp lượt sau
        record["error"] = f"{type(exc).__name__}: {exc}"
        record["total_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
        return record

    record["total_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
    record["status"] = ",".join(sec["status"] for sec in sections)
    record["labels"] = sorted({lb for sec in sections for lb in sec["labels"]})
    record["error_detail"] = "; ".join(sec["error"] for sec in sections if sec.get("error")) or None
    cells: list[dict[str, Any]] = []
    sources: dict[int, dict[str, Any]] = {}
    for fld in (f for sec in sections for f in sec["fields"]):
        for c in fld["cells"]:
            if c["period"] is None:
                continue
            ev = c.get("evidence") or {}
            quotes = [cit.get("quote_snippet") or "" for cit in ev.get("citations") or []]
            n = len(sources) + 1
            sources[n] = {"quotes": quotes, "doc_title": None, "page": None}
            value = c.get("value_number")
            cells.append(
                {
                    "code": fld["code"],
                    "period": c["period"],
                    "raw_value": c.get("display") or "",
                    "value": float(value) if value is not None else None,
                    "sources": [n] if quotes else [],
                }
            )
    record["evidence_cells"] = sum(1 for c in cells if c["sources"])
    record["table_rows"] = len(cells)
    record["unparsed_rows"] = 0
    record["grading"] = grade_run(spec, cells, sources)
    return record


def print_report(spec: dict[str, Any], runs: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    print(f"\n=== {spec['section']} — {len(runs)} lượt ===")
    for r in runs:
        head = f"Lượt {r['run_idx'] + 1}: {r.get('total_ms', 0) / 1000:.0f}s"
        if r.get("error"):
            print(f"{head} | LỖI: {r['error']}")
        if "grading" not in r:
            continue
        print(f"{head} | kết thúc: {r.get('termination_reason')} | bước: {r.get('iteration_steps')} | dòng bảng: {r['table_rows']} (không đọc được: {r['unparsed_rows']})")
        for row in r["grading"]["cells"]:
            src = {True: "nguồn có số", False: "NGUỒN KHÔNG CÓ SỐ", None: "-"}[row["source_contains_value"]]
            print(f"   {row['code']:<22} {row['period']:<8} {row['verdict']:<15} {src:<18} nhận: {row['got']}")
        if r["grading"]["extras_not_scored"]:
            print(f"   ô ngoài đáp án (không chấm): {len(r['grading']['extras_not_scored'])}")
        if r["grading"]["unknown_codes"]:
            print(f"   mã lạ: {', '.join(r['grading']['unknown_codes'])}")
    print("\n--- Tổng hợp ---")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


async def main_async(args: argparse.Namespace) -> int:
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    if args.workspace:
        spec["workspace_id"] = args.workspace
    prompt = build_prompt(spec)
    if args.print_prompt:
        print(prompt)
        return 0

    settings = get_eval_settings()
    async with httpx.AsyncClient() as client:
        token = await login_jwt(client, settings.eval_api_base_url, settings.eval_username, settings.eval_password)
        headers = {"Authorization": f"Bearer {token}"}
        runs = []
        for i in range(args.repeats):
            print(f"Đang chạy lượt {i + 1}/{args.repeats}...", flush=True)
            if args.source == "appraisal":
                runs.append(await run_once_appraisal(client, settings, headers, spec, i))
            else:
                runs.append(await run_once(client, settings, headers, spec, prompt, i))

    summary = summarize([r["grading"] for r in runs if "grading" in r])
    print_report(spec, runs, summary)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}.json"
    out.write_text(
        json.dumps({"spec": spec, "prompt": prompt, "runs": runs, "summary": summary}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nĐã ghi báo cáo: {out}")
    return 0


def main() -> None:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Thử trích xuất theo field cho một section của trang thẩm định")
    p.add_argument("--spec", default=str(DEFAULT_SPEC), help="File JSON mô tả section, field và đáp án")
    p.add_argument("--repeats", type=int, default=3, help="Số lượt chạy (LLM không tất định)")
    p.add_argument("--workspace", default=None, help="Ghi đè workspace_id trong spec")
    p.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    p.add_argument(
        "--source",
        choices=("appraisal", "chat"),
        default="appraisal",
        help="appraisal: sinh section qua API thẩm định và đọc từ GET /appraisal/pages/{id}; chat: cách cũ, đọc bảng trong câu trả lời",
    )
    p.add_argument("--print-prompt", action="store_true", help="Chỉ in prompt rồi thoát")
    raise SystemExit(asyncio.run(main_async(p.parse_args())))


if __name__ == "__main__":
    main()
