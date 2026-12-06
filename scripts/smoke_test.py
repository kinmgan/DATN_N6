"""Smoke test sau deploy (SEC-06). Chỉ GỌI API hiện có, không sửa dữ liệu nghiệp vụ ngoài 1 thread thử.

Chạy:
    python scripts/smoke_test.py --base-url https://your-domain.com \
        --admin-user admin --analyst-user analyst
Mật khẩu lấy từ biến môi trường SMOKE_ADMIN_PASSWORD / SMOKE_ANALYST_PASSWORD (hoặc --admin-password...,
nhưng nên dùng env để không lộ trong lịch sử shell). Không có giá trị mặc định.

Các bước: /health, /ready, login 2 role (+ analyst bị 403 ở API admin), hỏi đáp SSE, trích dẫn,
ingest (xác nhận tài liệu của workspace đã xử lý xong và có chunk). Thoát mã 1 nếu có bước FAIL.
Cờ --skip-llm bỏ qua hỏi đáp + trích dẫn khi chưa cấu hình LLM.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

import httpx

API = "/api/v1"
results: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> bool:
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""), flush=True)
    return ok


def login(c: httpx.Client, user: str, password: str) -> tuple[str | None, dict]:
    r = c.post(f"{API}/auth/login", json={"username": user, "password": password})
    if r.status_code != 200:
        return None, {}
    body = r.json()
    return body["access_token"], body.get("user", {})


def parse_sse(resp: httpx.Response):
    event = None
    for line in resp.iter_lines():
        if line.startswith("event:"):
            event = line[6:].strip()
        elif line.startswith("data:") and event:
            raw = line[5:].strip()
            try:
                yield event, json.loads(raw)
            except json.JSONDecodeError:
                yield event, raw


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--base-url", required=True)
    p.add_argument("--admin-user", default="admin")
    p.add_argument("--analyst-user", default="analyst")
    p.add_argument("--admin-password", default=os.environ.get("SMOKE_ADMIN_PASSWORD"))
    p.add_argument("--analyst-password", default=os.environ.get("SMOKE_ANALYST_PASSWORD"))
    p.add_argument("--question", default="Tóm tắt thông tin chính của hồ sơ này.")
    p.add_argument("--skip-llm", action="store_true")
    p.add_argument("--timeout", type=float, default=180.0)
    a = p.parse_args()

    if not a.admin_password or not a.analyst_password:
        print("Thiếu mật khẩu: đặt SMOKE_ADMIN_PASSWORD và SMOKE_ANALYST_PASSWORD", file=sys.stderr)
        return 2

    base = a.base_url.rstrip("/")
    with httpx.Client(base_url=base, timeout=30.0, follow_redirects=True) as c:
        # 1. health / ready
        try:
            r = c.get("/health")
            record("GET /health", r.status_code == 200, f"HTTP {r.status_code}")
            r = c.get("/ready")
            detail = json.dumps(r.json().get("checks", {}), ensure_ascii=False) if r.headers.get(
                "content-type", ""
            ).startswith("application/json") else f"HTTP {r.status_code}"
            record("GET /ready", r.status_code == 200, detail)
        except httpx.HTTPError as e:
            record("kết nối tới server", False, repr(e))
            return _summary()

        # 2. login 2 role
        admin_tok, admin_me = login(c, a.admin_user, a.admin_password)
        record("login admin", bool(admin_tok))
        analyst_tok, analyst_me = login(c, a.analyst_user, a.analyst_password)
        record("login analyst", bool(analyst_tok))
        if not (admin_tok and analyst_tok):
            return _summary()
        h_admin = {"Authorization": f"Bearer {admin_tok}"}
        h_analyst = {"Authorization": f"Bearer {analyst_tok}"}

        me = c.get(f"{API}/auth/me", headers=h_analyst)
        record("/auth/me (analyst)", me.status_code == 200, f"role={me.json().get('role') if me.status_code == 200 else '?'}")
        r = c.get(f"{API}/admin/users", headers=h_admin)
        record("admin gọi /admin/users", r.status_code == 200, f"HTTP {r.status_code}")
        r = c.get(f"{API}/admin/users", headers=h_analyst)
        record("analyst bị chặn ở /admin/users (403)", r.status_code == 403, f"HTTP {r.status_code}")
        r = c.get(f"{API}/workspaces")
        record("không token bị chặn (401)", r.status_code in (401, 403), f"HTTP {r.status_code}")

        # 3. workspace của analyst
        r = c.get(f"{API}/workspaces", headers=h_analyst)
        wss = r.json() if r.status_code == 200 else []
        ready = [w for w in wss if str(w.get("status", "")).upper() == "READY"]
        if not record("analyst có workspace READY", bool(ready), f"{len(wss)} workspace, {len(ready)} READY"):
            return _summary()
        ws_id = ready[0]["workspace_id"]

        # 4. ingest: tài liệu đã xử lý xong + có chunk
        r = c.get(f"{API}/workspaces/{ws_id}/documents", headers=h_analyst)
        docs = r.json().get("workspace_documents", []) if r.status_code == 200 else []
        done = [d for d in docs if d.get("content_id") and str(d.get("status", "")).upper() == "INDEXED"]
        record("ingest: workspace có tài liệu đã xử lý", bool(done), f"{len(done)}/{len(docs)} tài liệu")
        if done:
            r = c.get(f"{API}/workspaces/{ws_id}/documents/{done[0]['content_id']}/chunks", headers=h_analyst)
            n = len(r.json().get("chunks", [])) if r.status_code == 200 else 0
            record("ingest: tài liệu có chunk", n > 0, f"{n} chunk")

        if a.skip_llm:
            print("(bỏ qua hỏi đáp/trích dẫn do --skip-llm)")
            return _summary()

        # 5. hỏi đáp (SSE) + trích dẫn
        r = c.post(f"{API}/workspaces/{ws_id}/threads", headers=h_analyst, json={"title": "smoke-test"})
        if not record("tạo thread", r.status_code == 201, f"HTTP {r.status_code}"):
            return _summary()
        thread_id = r.json()["thread_id"]

        final, error, t0 = None, None, time.time()
        try:
            with c.stream(
                "POST",
                f"{API}/workspaces/{ws_id}/threads/{thread_id}/turns/stream",
                headers=h_analyst,
                json={"query": a.question},
                timeout=httpx.Timeout(a.timeout, connect=10.0),
            ) as resp:
                if resp.status_code != 200:
                    error = f"HTTP {resp.status_code}"
                else:
                    for ev, data in parse_sse(resp):
                        if ev == "final":
                            final = data.get("turn", {})
                            break
                        if ev == "error":
                            error = str(data)[:200]
                            break
                        if time.time() - t0 > a.timeout:
                            error = "timeout"
                            break
        except httpx.HTTPError as e:
            error = repr(e)
        answer = (final or {}).get("final_answer") or ""
        record("hỏi đáp: nhận câu trả lời cuối", bool(answer.strip()), error or f"{len(answer)} ký tự, {time.time() - t0:.1f}s")
        cites = [ci for ev in (final or {}).get("evidences", []) for ci in ev.get("citations", [])]
        record("trích dẫn: có ít nhất 1 citation", bool(cites), f"{len(cites)} citation")

    return _summary()


def _summary() -> int:
    failed = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(failed)}/{len(results)} PASS ===")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
