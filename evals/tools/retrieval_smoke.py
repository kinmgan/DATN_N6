"""Smoke test retrieval KHÔNG qua LLM (G1.3, evaluation v2).

Gọi trực tiếp `execute_hybrid_search` với đúng cấu hình của từng tool:
  - search_documents : workspace DHC, accounting_expansion + financial_signals, top_k=8
  - search_knowledge : KB đang hiệu lực, legal_signals, top_k=8
Mỗi truy vấn có (tool, tài liệu đích, chuỗi bắt buộc xuất hiện trong chunk). PASS nếu trong top-8 CỦA ĐÚNG TOOL có
chunk thuộc tài liệu đích và chứa đủ các chuỗi (so khớp bỏ dấu cách/chữ hoa). Cần embedding API (OpenRouter).

Chạy (từ repo root):  backend/.venv/Scripts/python.exe evals/tools/retrieval_smoke.py [--json out.json]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import unicodedata
import uuid
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from app.infrastructure.database import dispose_engine, session_scope  # noqa: E402
from app.modules import registry  # noqa: E402, F401
from app.modules.investigation.tools.hybrid_search import (  # noqa: E402
    execute_hybrid_search,
    resolve_knowledge_content_meta_map,
    resolve_workspace_content_meta_map,
)

WORKSPACE_ID = uuid.UUID("273b911a-d786-4ed9-b490-c6d3c2038256")
TOP_K = 8


@dataclass
class Case:
    cid: str
    tool: str  # search_documents | search_knowledge
    query: str
    doc: str  # chuỗi con của doc_title tài liệu đích
    must: list[str] = field(default_factory=list)  # tất cả phải có trong cùng 1 chunk


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.replace("đ", "d").replace("Đ", "D"))
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    return re.sub(r"\s+", "", s)


CASES: list[Case] = [
    # ---- Hồ sơ DHC: tài liệu mới (chuỗi must lấy từ văn bản đã index, đã đối chiếu PDF gốc) ----
    Case("W01", "search_documents", "tiền và các khoản tương đương tiền 30/06/2026 báo cáo tình hình tài chính riêng", "6 tháng 2026", ["148.185.978.129"]),
    Case("W02", "search_documents", "vay ngắn hạn ngân hàng chi tiết ngày đáo hạn lãi suất hình thức đảm bảo Ngoại thương Tiền Giang", "6 tháng 2026", ["335.196.564.308"]),
    Case("W03", "search_documents", "Nghị quyết số 16 hạn mức tín dụng BIDV Bến Tre 600 tỷ", "số 16", ["600.000.000.000"]),
    Case("W04", "search_documents", "BIDV Bến Tre có quyền xử lý tài sản bảo đảm không cần sự đồng ý của Hội đồng quản trị", "số 16", ["BIDV Bến Tre có quyền xử lý"]),
    Case("W05", "search_documents", "Vietcombank Tiền Giang tổng hạn mức tín dụng 800 tỷ đồng", "số 41", ["800.000.000.000"]),
    Case("W06", "search_documents", "tài sản thế chấp Vietcombank Tiền Giang máy in màu giấy chứng nhận quyền sử dụng đất", "số 41", ["DL 122382"]),
    Case("W07", "search_documents", "VietinBank Bến Tre tổng hạn mức tín dụng ngắn hạn 390 tỷ đồng", "số 27", ["390.000.000.000"]),
    Case("W08", "search_documents", "tài sản bảo đảm hàng hóa luân chuyển các khoản phải thu giá trị tối thiểu bằng số dư tín dụng không có bảo đảm", "số 27", ["các khoản phải thu luân chuyển"]),
    Case("W09", "search_documents", "kế hoạch năm 2026 tổng doanh thu Công ty Cổ phần Đông Hải Bến Tre 3.235 tỷ đồng", "ĐHĐCĐ", ["3.235"]),
    Case("W10", "search_documents", "chuẩn bị nguồn góp vốn qua Công ty TNHH Giấy Giao Long năm 2026 khoảng 350 tỷ", "ĐHĐCĐ", ["350 tỷ"]),
    Case("W11", "search_documents", "nhu cầu vốn lưu động phương án vay vốn VietinBank Bến Tre 2026", "phương án trả nợ", ["vốn lưu động"]),
    Case("W12", "search_documents", "giấy đề nghị vay vốn kiêm phương án trả nợ số tiền đề nghị vay", "phương án trả nợ", ["vay"]),
    Case("W13", "search_documents", "vốn cổ phần 965.912.060.000 tình hình thay đổi vốn chủ sở hữu", "6 tháng 2026", ["965.912.060.000"]),
    Case("W14", "search_documents", "đầu tư nắm giữ đến ngày đáo hạn ngắn hạn tiền gửi có kỳ hạn", "6 tháng 2026", ["553.785.706.722"]),
    Case("W16", "search_documents", "tiền gửi có kỳ hạn ngân hàng Sài Gòn Thương Tín Nam Á Việt Nam Thịnh Vượng trái phiếu Vietjet Air", "6 tháng 2026", ["553.785.706.722"]),
    Case("W15", "search_documents", "dư nợ vay ngắn hạn ngân hàng tại ngày 31/12/2025", "DHC", ["872.155.372.117"]),
    # ---- KB ----
    Case("K01", "search_knowledge", "Thông tư 39 những nhu cầu vốn không được cho vay trả nợ vay tại tổ chức tín dụng khác", "L01", ["Điều 8"]),
    Case("K02", "search_knowledge", "chính sách không tài trợ góp vốn mua cổ phần thanh toán chi phí đã phát sinh quá 6 tháng", "P01", ["POL-PUR-002"]),
    Case("K03", "search_knowledge", "giới hạn tín dụng đối với một khách hàng 13% 21% vốn tự có Điều 136", "L02", ["136"]),
    Case("K04", "search_knowledge", "phân loại nợ nhóm 3 quá hạn trên 90 ngày", "L04", ["nhóm 3"]),
    Case("K05", "search_knowledge", "chính sách DemoBank nghị quyết phải bao phủ số tiền vay POL-DOC-003", "P01", ["POL-DOC-003"]),
    Case("K06", "search_knowledge", "cách tính nhu cầu vốn lưu động theo phương án kinh doanh vòng quay vốn", "M04", ["vốn lưu động"]),
    Case("K07", "search_knowledge", "thông tin tín dụng CIC khách hàng vay quyền khai thác", "L05", ["cic"]),
    Case("K08", "search_knowledge", "tài sản bảo đảm hình thành trong tương lai đăng ký biện pháp bảo đảm", "L06", ["bảo đảm"]),
]


async def run(json_out: str | None) -> int:
    report: list[dict] = []
    fails = 0
    try:
        async with session_scope() as session:
            ws_map = await resolve_workspace_content_meta_map(session, workspace_id=WORKSPACE_ID)
            kb_map = await resolve_knowledge_content_meta_map(session)
            print(f"workspace docs={len(ws_map)}  KB active docs={len(kb_map)}\n")
            for c in CASES:
                is_ws = c.tool == "search_documents"
                results, _ = await execute_hybrid_search(
                    session,
                    query=c.query,
                    content_meta_map=ws_map if is_ws else kb_map,
                    top_k=TOP_K,
                    enable_accounting_expansion=is_ws,
                    enable_financial_signals=is_ws,
                    enable_legal_signals=not is_ws,
                )
                top = results[:TOP_K]
                hit_rank = None
                for i, r in enumerate(top, 1):
                    if c.doc.lower() in r["doc_title"].lower() and all(_norm(m) in _norm(r["quote"]) for m in c.must):
                        hit_rank = i
                        break
                ok = hit_rank is not None
                fails += 0 if ok else 1
                print(f"[{'PASS' if ok else 'FAIL'}] {c.cid} {c.tool} rank={hit_rank} :: {c.query}")
                for i, r in enumerate(top, 1):
                    snip = re.sub(r"\s+", " ", r["quote"])[:70]
                    print(f"    {i}. {r['doc_title'][:38]:38} p{r['page_number']} | {snip}")
                report.append({"id": c.cid, "tool": c.tool, "query": c.query, "target": c.doc, "must": c.must,
                               "pass": ok, "hit_rank": hit_rank,
                               "top": [{"doc_title": r["doc_title"], "page": r["page_number"], "content_id": r["content_id"]} for r in top]})
    finally:
        await dispose_engine()
    print(f"\nTổng: {len(CASES) - fails}/{len(CASES)} PASS")
    if json_out:
        Path(json_out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if fails else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    sys.exit(asyncio.run(run(ap.parse_args().json)))
