"""AI-05 (phần B): đo KV/prefix cache thật trên vLLM.

Khởi động vLLM với CẢ HAI cờ (thiếu cờ thứ hai thì `cached_tokens` luôn trống):
    vllm serve <model> --enable-prefix-caching --enable-prompt-tokens-details --api-key <key> ...
A/B: chạy lại sau khi khởi động vLLM với --no-enable-prefix-caching.

Chạy (trong venv backend):
    python scripts/measure_prefix_cache.py --base-url http://localhost:8000/v1 --model <model> --api-key <key>

Chỉ gửi SYSTEM_PROMPT, định nghĩa tool và dữ liệu giả; không gửi dữ liệu hồ sơ.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.modules.investigation.agent.prompts import (  # noqa: E402
    SYSTEM_PROMPT,
    build_intent_gate_messages,
    build_shared_prefix_messages,
)
from app.modules.investigation.tools import build_default_tools  # noqa: E402


def _call(client: httpx.Client, model: str, messages: list, tools: list | None) -> dict:
    body: dict = {"model": model, "messages": messages, "max_tokens": 1, "temperature": 0}
    if tools:
        body["tools"] = tools
    start = time.perf_counter()
    res = client.post("/chat/completions", json=body)
    elapsed = time.perf_counter() - start
    res.raise_for_status()
    usage = res.json().get("usage") or {}
    details = usage.get("prompt_tokens_details")
    return {
        "prompt": usage.get("prompt_tokens", 0),
        # None = server không báo (thiếu --enable-prompt-tokens-details), khác với 0 = không trúng cache
        "cached": details.get("cached_tokens", 0) if details else None,
        "seconds": elapsed,
    }


def _metrics(base_url: str) -> dict[str, float]:
    """Các counter có chữ `prefix_cache` trên /metrics (tên khác nhau theo phiên bản vLLM)."""
    try:
        text = httpx.get(base_url.removesuffix("/v1") + "/metrics", timeout=10).text
    except httpx.HTTPError:
        return {}
    out: dict[str, float] = {}
    for line in text.splitlines():
        if "prefix_cache" in line and not line.startswith("#") and "_created" not in line:
            name, _, value = line.rpartition(" ")
            out[name] = float(value)
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định cp1252
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default=os.environ.get("LLM_BASE_URL", "http://localhost:8000/v1"))
    parser.add_argument("--model", default=os.environ.get("LLM_MODEL"), required=not os.environ.get("LLM_MODEL"))
    parser.add_argument("--api-key", default=os.environ.get("LLM_API_KEY", "EMPTY"))
    args = parser.parse_args()

    tools = [t.spec() for t in build_default_tools(uuid.UUID(int=0), embedder=object())]  # type: ignore[arg-type]
    # Tiền tố duy nhất mỗi lần chạy để lần gọi đầu luôn là "cache lạnh".
    system = f"[phiên đo {uuid.uuid4().hex}]\n{SYSTEM_PROMPT}"
    base = build_shared_prefix_messages(system, [], "Doanh thu thuần năm 2025 là bao nhiêu?")
    step1 = base + [
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "search_documents", "arguments": json.dumps({"query": "doanh thu"})},
                }
            ],
        },
        {"role": "tool", "tool_call_id": "call_1", "name": "search_documents", "content": "Doanh thu 100. " * 200},
    ]

    scenarios = [
        ("1. intent gate (cache lạnh)", build_intent_gate_messages(base), None),
        ("2. agent bước 0 (sau gate, có tools)", base, tools),
        ("3. agent bước 0 lặp lại y hệt", base, tools),
        ("4. agent bước 1 (nối thêm kết quả tool)", step1, tools),
        ("5. tổng hợp cuối (bỏ tools)", step1, None),
    ]

    before = _metrics(args.base_url)
    headers = {"Authorization": f"Bearer {args.api_key}"}
    with httpx.Client(base_url=args.base_url, headers=headers, timeout=300) as client:
        print(f"{'kịch bản':<42}{'prompt':>8}{'cached':>8}{'tỷ lệ':>8}{'giây':>8}")
        for label, messages, call_tools in scenarios:
            r = _call(client, args.model, messages, call_tools)
            cached = "n/a" if r["cached"] is None else r["cached"]
            ratio = "n/a" if r["cached"] is None or not r["prompt"] else f"{r['cached'] / r['prompt']:.0%}"
            print(f"{label:<42}{r['prompt']:>8}{cached:>8}{ratio:>8}{r['seconds']:>8.2f}")

    after = _metrics(args.base_url)
    if after:
        print("\nDelta counter /metrics (gồm cả request của người khác nếu server đang dùng chung):")
        for name, value in after.items():
            print(f"  {name}: +{value - before.get(name, 0):.0f}")
    else:
        print("\nKhông đọc được counter prefix_cache từ /metrics.")


if __name__ == "__main__":
    main()
