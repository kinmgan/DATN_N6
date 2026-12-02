"""Nạp 15 file knowledge_base/**/*.md qua API Knowledge (quyền admin) + hết hạn KB cũ (G1.2, evaluation v2).

Dùng API chính thức của backend (JWT, `require_admin`), không bypass xác thực. Idempotent theo tiêu đề.
Tài khoản: biến môi trường G1_USERNAME / G1_PASSWORD (mặc định: tài khoản admin dev trong scripts/seed.py).

Chạy:
    backend/.venv/Scripts/python.exe evals/tools/load_knowledge_base.py --base-url http://127.0.0.1:8765/api/v1 \
        [--expire-old-before 2026-12-01]
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
KB_DIR = REPO_ROOT / "knowledge_base"
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Tiêu đề danh mục: có cả mã thư mục lẫn tên thân thiện (search_knowledge.category lọc ILIKE theo title).
CATEGORIES = {
    "01_statutory_law": "Pháp luật & văn bản pháp quy (01_statutory_law)",
    "02_synthetic_policy": "Chính sách nội bộ DemoBank - synthetic (02_synthetic_policy)",
    "03_methodology_playbooks": "Playbook phương pháp thẩm định (03_methodology_playbooks)",
    "04_reference_schemas": "Bảng tra cứu & thuật ngữ tham chiếu (04_reference_schemas)",
}
# Các tiêu đề cũ do seed/upload thủ công; sẽ đặt expiry_date (không xóa).
OLD_VERSION_HINT_DATE = "2026-12-01"


def parse_front_matter(text: str) -> dict[str, str]:
    m = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
    out: dict[str, str] = {}
    if not m:
        return out
    for line in m.group(1).splitlines():
        km = re.match(r"^([A-Za-z_]+):\s*(.*)$", line)
        if km:
            out[km.group(1)] = km.group(2).strip().strip('"')
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:8765/api/v1")
    ap.add_argument("--expire-old-before", default=OLD_VERSION_HINT_DATE)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    user = os.environ.get("G1_USERNAME", "admin")
    pwd = os.environ.get("G1_PASSWORD", "admin123")  # tài khoản dev của scripts/seed.py (chỉ local)

    with httpx.Client(base_url=args.base_url, timeout=300) as c:
        r = c.post("/auth/login", json={"username": user, "password": pwd})
        r.raise_for_status()
        c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"

        # 1. Danh mục
        existing_cats = {x["title"]: x["knowledge_category_id"] for x in c.get("/knowledge/categories", params={"limit": 200}).json()["items"]}
        cat_ids: dict[str, str] = {}
        for folder, title in CATEGORIES.items():
            if title in existing_cats:
                cat_ids[folder] = existing_cats[title]
            elif not args.dry_run:
                cat_ids[folder] = c.post("/knowledge/categories", json={"title": title}).json()["knowledge_category_id"]
                print(f"[CAT] tạo: {title}")
            else:
                print(f"[DRY][CAT] sẽ tạo: {title}")

        # 2. Tài liệu hiện có (để idempotent + tìm bản cũ)
        docs: list[dict] = []
        off = 0
        while True:
            page = c.get("/knowledge/documents", params={"limit": 100, "offset": off}).json()
            docs.extend(page["items"])
            off += 100
            if off >= page["total"]:
                break
        existing_titles = {d["latest_version"]["title"] for d in docs if d.get("latest_version")}

        new_titles: set[str] = set()
        for folder in CATEGORIES:
            for f in sorted((KB_DIR / folder).glob("*.md")):
                text = f.read_text(encoding="utf-8")
                fm = parse_front_matter(text)
                code = f.stem.split("_", 1)[0]
                title = f"{code} - {fm.get('title', f.stem)}"[:500]
                new_titles.add(title)
                if title in existing_titles:
                    print(f"[BO QUA] đã có: {title[:80]}")
                    continue
                if args.dry_run:
                    print(f"[DRY] sẽ nạp {f.name} -> {folder} eff={fm.get('effective_date')}")
                    continue
                data = {"knowledge_category_id": cat_ids[folder], "title": title}
                if fm.get("effective_date"):
                    data["effective_date"] = fm["effective_date"]
                resp = c.post(
                    "/knowledge/documents",
                    data=data,
                    files={"file": (f.name, text.encode("utf-8"), "text/markdown")},
                )
                if resp.status_code >= 400:
                    print(f"[LỖI] {f.name}: {resp.status_code} {resp.text[:300]}")
                    continue
                d = resp.json()
                print(f"[NẠP] {f.name} doc_id={d['doc_id']} content_id={d['versions'][0]['content_id']}")

        # 3. Hết hạn bản cũ (không xóa)
        for d in docs:
            v = d.get("latest_version")
            if not v or v["title"] in new_titles:
                continue
            if v.get("expiry_date") and v["expiry_date"] <= args.expire_old_before:
                print(f"[BO QUA] đã hết hạn: {v['title'][:60]}")
                continue
            if args.dry_run:
                print(f"[DRY] sẽ hết hạn: {v['title'][:70]}")
                continue
            resp = c.patch(f"/knowledge/versions/{v['version_id']}", json={"expiry_date": args.expire_old_before})
            print(f"[EXPIRE] {v['title'][:70]} -> {resp.status_code} {resp.text[:150] if resp.status_code >= 400 else ''}")


if __name__ == "__main__":
    main()
