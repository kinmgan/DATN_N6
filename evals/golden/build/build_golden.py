"""Nguồn DUY NHẤT sinh `evals/golden/golden_set.json` (golden v2.0.0) — G3.1 của kế hoạch re-evaluation.

Quy tắc:
  * KHÔNG sửa tay `golden_set.json`. Mọi thay đổi làm trong `golden_lib.py` / `golden_questions.py` / file này rồi chạy lại.
  * Đầu vào: `evals/golden/golden_set.v1.1.0.json` (bản đóng băng) + bản vá 30 câu cũ + 22 câu mới + DB.
  * `calc.expected` và mọi con số suy diễn tính bằng Decimal (`safe_eval_decimal`).
  * `locations` của evidence workspace/knowledge KHÔNG viết tay: sinh bằng `discover_locations.find_locations`
    (mọi (tài liệu, trang) mà văn bản ghép các chunk cùng trang chứa đủ `must_contain_*`). Cần DB; không có DB (`--no-db`)
    thì dùng `locations_snapshot.json` (được ghi mỗi lần chạy có DB).

Chạy (repo root):
    backend/.venv/Scripts/python.exe evals/golden/build/build_golden.py            # sinh golden + snapshot + build_report.json
    backend/.venv/Scripts/python.exe evals/golden/build/build_golden.py --no-db    # dùng snapshot (không cần DB)
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import json
import re
import sys
from pathlib import Path
from typing import Any

BUILD_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BUILD_DIR))

import discover_locations as dl  # noqa: E402
import golden_lib as gl  # noqa: E402
import golden_questions as gq  # noqa: E402

from evals.schemas import GoldenDataset  # noqa: E402
from evals.validate import safe_eval_decimal  # noqa: E402

REPORT_PATH = BUILD_DIR / "build_report.json"


# ---------------------------------------------------------------------------
# Locations: live discovery hoặc snapshot
# ---------------------------------------------------------------------------
class Resolver:
    def __init__(self, corpus: dl.Corpus | None, snapshot: dict[str, Any]) -> None:
        self.corpus = corpus
        self.snapshot = snapshot
        self.new_snapshot: dict[str, Any] = {}

    def hits(self, spec: dict[str, Any]) -> list[tuple[str, int | None]]:
        key = json.dumps([spec["source"], spec["all"], spec["any"], spec["docs"]], ensure_ascii=False)
        if self.corpus is not None:
            docs = {gl.DOCS[k]["cid"] for k in spec["docs"]} if spec["docs"] else None
            hs = dl.find_locations(self.corpus, spec["all"], spec["any"], scope=spec["source"], docs=docs)
            res = [(gl.CID2KEY[h.content_id], h.page) for h in hs if h.content_id in gl.CID2KEY]
        else:
            if key not in self.snapshot:
                raise SystemExit(f"Snapshot thiếu evidence {key}; chạy lại có DB để làm mới snapshot.")
            res = [(k, p) for k, p in self.snapshot[key]]
        self.new_snapshot[key] = [[k, p] for k, p in res]
        return res


def build_evidence(qid: str, spec: dict[str, Any], rs: Resolver, report: dict[str, Any]) -> dict[str, Any]:
    if spec["source"] in ("cic", "t24"):
        ev = {"id": spec["id"], "source": spec["source"], "field": spec["field"], "expect_contains": spec["expect"], "synthetic": True}
        return ev
    hits = rs.hits(spec)
    if not hits:
        raise SystemExit(f"{qid}:{spec['id']} không có vị trí nào trong DB cho {spec['all']} / {spec['any']}")
    seen: set[tuple[str, int | None]] = set()
    locs: list[dict[str, Any]] = []
    for key, page in hits:
        page_out = page if gl.DOCS[key]["pages"] is not None else None
        if (key, page_out) in seen:
            continue
        seen.add((key, page_out))
        locs.append({"doc_ref": key, "page": page_out})
    # vị trí chính: ưu tiên tài liệu trong `first`, mặc định vị trí đầu tiên theo thứ tự tài liệu ưa thích
    primary = locs[0]
    for pref in spec.get("first") or []:
        cand = next((loc for loc in locs if loc["doc_ref"] == pref), None)
        if cand:
            primary = cand
            break
    ev: dict[str, Any] = {
        "id": spec["id"], "source": spec["source"], "must_contain_all": spec["all"], "must_contain_any": spec["any"],
        "page": primary["page"], "doc_ref": primary["doc_ref"], "content_hint": gl.DOCS[primary["doc_ref"]]["hint"],
        "locations": locs,
    }
    if spec.get("article"):
        ev["article"] = spec["article"]
    if all(loc["doc_ref"] in gl.SYNTHETIC_DOCS for loc in locs):
        ev["synthetic"] = True
    report.setdefault("evidence_hits", {})[f"{qid}:{spec['id']}"] = {
        "n_locations": len(locs), "docs": sorted({loc["doc_ref"] for loc in locs}),
        "warnings": dl.string_warnings(spec["all"]) + ([f"khớp {len(locs)} vị trí"] if len(locs) > dl.MAX_LOCATIONS else []),
    }
    return ev


# ---------------------------------------------------------------------------
# calc, fact_sheet, header
# ---------------------------------------------------------------------------
def fix_calc(q: dict[str, Any]) -> None:
    for c in q.get("calc", []):
        val = safe_eval_decimal(c["expression"])
        # đúng bằng kết quả Decimal: số nguyên -> int; số thực -> float đầy đủ (golden v2 yêu cầu khớp 1e-9)
        c["expected"] = int(val) if val == val.to_integral_value() else float(val)


def fs(value: Any, unit: str, source: str, page: int | None, raw: str, display: str | None = None, synthetic: bool = False) -> dict[str, Any]:
    e: dict[str, Any] = {"value": value, "unit": unit, "source": source, "page": page, "raw_text": raw}
    if display:
        e["display"] = display
    if synthetic:
        e["synthetic"] = True
    return e


def build_fact_sheet(base: dict[str, Any]) -> dict[str, Any]:
    sheet = copy.deepcopy(base)
    for k in ("credit_limit_single_2026_pct", "credit_limit_group_2026_pct"):
        sheet[k]["source"] = "kb_L02"
        sheet[k]["page"] = None
    for k, e in sheet.items():
        if e["source"] in ("seed_cic", "seed_t24"):
            e["synthetic"] = True
    sheet["cic_total_outstanding"]["raw_text"] = ("total_outstanding_debt_vnd: 917580568886 (kỳ báo cáo 31/12/2025; = tổng 3 khoản vay TM 22 BCTC HN 2025, số HỢP NHẤT; "
                                                  "số công ty mẹ 31/12/2025 là 872.155.372.117)")
    T = gl.ty
    s6 = "bctc_6t_2026"
    add: dict[str, Any] = {
        "bctc6t_cash": fs(148185978129, "VND", s6, 7, "110 | I. Tiền và các khoản tương đương tiền | 4 | 148.185.978.129 | 177.340.646.169"),
        "bctc6t_st_investments": fs(855683847999, "VND", s6, 7, "120 | II. Đầu tư tài chính ngắn hạn | 855.683.847.999 | 679.864.586.570 (mã 123 Đầu tư nắm giữ đến ngày đáo hạn ngắn hạn, TM 5)"),
        "bctc6t_short_term_borrowings": fs(1035933042412, "VND", s6, 8, "321 | 8. Vay ngắn hạn | 20 | 1.035.933.042.412 | 872.155.372.117"),
        "bctc6t_borrowings_open": fs(872155372117, "VND", s6, 8, "321 | 8. Vay ngắn hạn | 20 | 1.035.933.042.412 | 872.155.372.117 (số đầu kỳ 01/01/2026 = 31/12/2025, công ty mẹ)"),
        "bctc6t_current_assets": fs(2216031066451, "VND", s6, 7, "A. TÀI SẢN NGẮN HẠN | 100 | 2.216.031.066.451 | 1.986.738.502.724"),
        "bctc6t_current_assets_open": fs(1986738502724, "VND", s6, 7, "A. TÀI SẢN NGẮN HẠN | 100 | 2.216.031.066.451 | 1.986.738.502.724 (số đầu kỳ, trình bày lại)"),
        "bctc6t_liabilities": fs(1445177661828, "VND", s6, 8, "C. NỢ PHẢI TRẢ | 300 | 1.445.177.661.828 | 1.298.751.528.903 (toàn bộ nợ ngắn hạn)"),
        "bctc6t_equity": fs(2434768789222, "VND", s6, 8, "D. VỐN CHỦ SỞ HỮU | 400 | 21 | 2.434.768.789.222 | 2.153.537.694.833"),
        "bctc6t_total_assets": fs(3879946451050, "VND", s6, 7, "TỔNG CỘNG TÀI SẢN (280 = 100 + 200) | 280 | 3.879.946.451.050 | 3.452.289.223.736"),
        "bctc6t_share_capital": fs(965912060000, "VND", s6, 8, "1. Vốn cổ phần | 411 | 965.912.060.000 | 965.912.060.000"),
        "bctc6t_new_shares": fs(9658414, "count", s6, 38, "Công ty đã thực hiện phân phối 9.658.414 cổ phiếu (TM 33; PDF tr.38 đã đối chiếu ảnh gốc)"),
        "bctc6t_dividend_advance": fs(96591206000, "VND", s6, 38, "chi trả cổ tức tạm ứng đợt 1 năm 2026 bằng tiền ... tổng giá trị là 96.591.206.000 VND (22/07/2026)"),
        "bctc6t_net_revenue": fs(1833780142228, "VND", s6, 9, "3. Doanh thu thuần về bán hàng (10 = 01 - 02) | 10 | 1.833.780.142.228 | 1.571.376.727.977"),
        "bctc6t_gross_profit": fs(445217984947, "VND", s6, 9, "5. Lợi nhuận gộp về bán hàng (20 = 10 - 11) | 20 | 445.217.984.947 | 219.980.482.093"),
        "bctc6t_gross_profit_6t25": fs(219980482093, "VND", s6, 9, "5. Lợi nhuận gộp về bán hàng (20 = 10 - 11) | 20 | 445.217.984.947 | 219.980.482.093 (kỳ trước = 6T/2025)"),
        "bctc6t_interest_expense": fs(26993410299, "VND", s6, 33, "TM 24 Chi phí lãi vay 26.993.410.299 | 14.819.292.571 (cũng B02a mã 24, tr.9)"),
        "bctc6t_deposit_interest": fs(26265631348, "VND", s6, 33, "TM 22.2 Lãi tiền gửi có kỳ hạn 26.265.631.348 | 14.009.426.070 (PDF tr.33 đã đối chiếu ảnh gốc)"),
        "bctc6t_ggl_injection": fs(250000000000, "VND", s6, 36, "TM 29 Công ty TNHH Giấy Giao Long ... Góp vốn 250.000.000.000 | 92.296.800.000 (PDF tr.36 đã đối chiếu ảnh gốc)"),
        "bctc6t_net_debt": fs(32063216284, "VND", "derived", None, "= 1.035.933.042.412 − (148.185.978.129 + 855.683.847.999); suy diễn bằng Decimal", display=f"{T(gl.NET_DEBT)} tỷ đồng"),
        "bctc6t_loan_vcb": fs(335196564308, "VND", s6, 30, "TM 20: Ngân hàng TMCP Ngoại thương Việt Nam - CN Tiền Giang 335.196.564.308"),
        "bctc6t_loan_bidv": fs(284076299302, "VND", s6, 30, "TM 20: BIDV - CN Bến Tre 284.076.299.302"),
        "bctc6t_loan_vietinbank": fs(216777906235, "VND", s6, 30, "TM 20: Ngân hàng TMCP Công Thương Việt Nam - CN Bến Tre 216.777.906.235 (phải thu 200 tỷ, hàng tồn kho 100 tỷ)"),
        "bctc6t_loan_hsbc": fs(199882272567, "VND", s6, 30, "TM 20: HSBC (Việt Nam) 199.882.272.567 (phải thu 200 tỷ)"),
        "bctc6t_receivable_pledged": fs(400000000000, "VND", s6, 23, "TM 6 (*) đã thế chấp một phần phải thu khách hàng 400.000.000.000 VND (PDF tr.23 đã đối chiếu ảnh gốc)"),
        "bctc6t_inventory_pledged": fs(200000000000, "VND", s6, 25, "TM 9 (*) đã thế chấp một phần hàng tồn kho 200.000.000.000 VND (PDF tr.25 đã đối chiếu ảnh gốc)"),
        "nq16_limit": fs(600000000000, "VND", "nq16_bidv", 2, "Tổng hạn mức tín dụng ngắn hạn là 600.000.000.000 đồng ... gồm vay ngắn hạn, bảo lãnh, mở LC (PDF tr.2 đã đối chiếu ảnh gốc)"),
        "nq41_limit": fs(800000000000, "VND", "nq41_vcb_tien_giang", 3, "tổng hạn mức tín dụng ... là 800.000.000.000 đồng (PDF tr.3 đã đối chiếu ảnh gốc)"),
        "nq27_limit": fs(390000000000, "VND", "nq27_vietinbank", 3, "Tổng hạn mức tín dụng ngắn hạn là 390.000.000.000 đồng (PDF tr.3 đã đối chiếu ảnh gốc)"),
        "dhdcd_plan_revenue_total": fs(3660000000000, "VND", "dhdcd_2026", 13, "I. Tổng Doanh thu | tỷ đồng | 3.660 (PDF tr.13 đã đối chiếu ảnh gốc)"),
        "dhdcd_plan_revenue_parent": fs(3235000000000, "VND", "dhdcd_2026", 13, "1. Công ty Cổ phần Đông Hải Bến Tre | tỷ đồng | 3.235"),
        "dhdcd_plan_npat": fs(300000000000, "VND", "dhdcd_2026", 13, "II. Lợi nhuận sau thuế | tỷ đồng | 300"),
        "dhdcd_ggl_plan": fs(350000000000, "VND", "dhdcd_2026", 14, "góp vốn qua Công ty TNHH Giấy Giao Long trong năm 2026 khoảng 350 tỷ đồng (đã góp trong tháng 2/2026 100 tỷ đồng) (PDF tr.14 đã đối chiếu ảnh gốc)"),
        "dhdcd_revenue_parent_2025": fs(3328800000000, "VND", "dhdcd_2026", 11, "1. Đông Hải Bến Tre | 3.218 | 3.328,8 (thực hiện 2025, tỷ đồng)"),
        "dhdcd_st_bank_debt_2025": fs(872155372117, "VND", "dhdcd_2026", 11, "Dư nợ vay ngắn hạn ngân hàng tại ngày 31/12/2025: 872.155.372.117 đồng (công ty mẹ; PDF tr.11 đã đối chiếu ảnh gốc)"),
        "pa_need": fs(1632710000000, "VND", "phuong_an_vay", None, "2. Tổng nhu cầu vốn lưu động của phương án: 1.632,71 tỷ đồng (Phụ lục 1 dòng 10)", synthetic=True),
        "pa_vldr": fs(770850000000, "VND", "phuong_an_vay", None, "Vốn lưu động ròng (tài sản ngắn hạn trừ nợ ngắn hạn tại 30/06/2026): 770,85 tỷ đồng", synthetic=True),
        "pa_other_banks": fs(819160000000, "VND", "phuong_an_vay", None, "Vốn vay ngắn hạn tại các TCTD khác (dư nợ tại 30/06/2026): 819,16 tỷ đồng", synthetic=True),
        "pa_limit": fs(390000000000, "VND", "phuong_an_vay", None, "Hạn mức tín dụng ngắn hạn 390.000.000.000 đồng; thời hạn duy trì hạn mức 12 tháng", synthetic=True),
        "pa_revenue_12m": fs(3667560000000, "VND", "phuong_an_vay", None, "10.2. Doanh thu thuần 3.667,56 (= 6T/2026 × 2)", synthetic=True),
        "pa_collateral": fs(300000000000, "VND", "phuong_an_vay", None, "Tổng giá trị tài sản bảo đảm | 300.000.000.000 (phải thu 200 tỷ + hàng tồn kho 100 tỷ)", synthetic=True),
        "p01_current_ratio_min_manufacturing": fs(1.0, "ratio", "kb_P01", None, "Current Ratio | ≥ 1,10 | ≥ 1,00 | ≥ 1,05 | SOFT (cột Sản xuất / Chế biến ≥ 1,00)", synthetic=True),
        "p01_de_max_manufacturing": fs(2.5, "ratio", "kb_P01", None, "D/E | ≤ 3,5 | ≤ 2,5 | ≤ 4,0 | HARD (cột Sản xuất / Chế biến ≤ 2,5)", synthetic=True),
        "p01_ned003_threshold_pct": fs(30, "%", "kb_P01", None, "POL-NED-003: Doanh thu kế hoạch tăng > 30% so với thực hiện năm gần nhất → phải có hợp đồng đầu ra", synthetic=True),
        "p01_sim_bank_capital": fs(20000000000000, "VND", "kb_P01", None, "Vốn tự có giả lập của DemoBank: 20.000 tỷ đồng (POL-LIM-001)", synthetic=True),
    }
    sheet.update(add)
    return sheet


def build_documents() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, d in gl.DOCS.items():
        e: dict[str, Any] = {"content_hint": d["hint"], "scope": d["scope"], "content_id": d["cid"], "title": d["title"], "doc_type": d["doc_type"]}
        if d.get("pages") is not None:
            e["pages"] = d["pages"]
        e["note"] = d["note"]
        if d.get("synthetic"):
            e["synthetic"] = True
        out[key] = e
    return out


CONVENTIONS = {
    "page": ("Số trang vật lý của file PDF (1-based), khớp document_chunks.page_number. BCTN: số in = số PDF; BCTC HN 2025: PDF = in + 3; BCTC riêng 6T/2026 và ĐHĐCĐ 2026: PDF = in + 2. "
             "DOCX và Markdown (KB) không có trang vật lý: page = null và evidence dùng must_contain đặc trưng (D5)."),
    "numeric.unit": {"VND": "đồng", "%": "giá trị phần trăm (62.30 nghĩa là 62,30%)", "ratio": "số lần (1.87 lần)", "count": "số đếm", "days": "số ngày"},
    "tolerance": "sai số tương đối |a-g|/|g|; 0 = khớp tuyệt đối. G4 sẽ chuyển sang sai số theo độ chính xác hiển thị.",
    "numeric.anchors": "Danh sách any-of các thực thể/mốc/đơn vị mà con số phải đứng gần (cửa sổ ± N từ) để được tính đúng (G4.2). G3 chỉ khai báo; scorer v1.1 bỏ qua.",
    "synthetic": ("Dữ liệu mô phỏng, không phải tài liệu thật: seed CIC/T24, phương án vay DOCX (phuong_an_vay), chính sách P01/P02 (kb_P01, kb_P02). Đánh dấu bằng synthetic=true ở fact_sheet, gold_fact, gold_evidence, "
                  "câu hỏi và documents để tách 'năng lực đọc tài liệu thật' khỏi 'năng lực trên kịch bản mô phỏng'."),
    "time_anchor": ("as_of_date = 2026-09-30. Mọi câu dùng số liệu có nhiều mốc đều nêu mốc trong câu hỏi: BCTC hợp nhất 31/12/2025, BCTC riêng 30/06/2026, CIC kỳ 31/12/2025 (seed chưa cập nhật theo D4), T24 30/09/2026."),
    "evidence_locations": ("gold_evidence.locations là danh sách any-of các vị trí (doc_ref, page) do discover_locations sinh từ document_chunks trong DB (không viết tay); page=null nghĩa là trang bất kỳ (DOCX/MD)."),
    "ids": "Câu v1.1 giữ nguyên id (A01-D30). Câu mới đánh số tiếp theo thứ tự nhóm: A31-A35, B36-B40, C41-C44, D45-D47, E48-E52.",
    "expected_findings": "Nhóm E (và C41-C43 đóng vai F6-F8): danh sách phát hiện kỳ vọng (id F1-F8, severity, điều kiện đạt, behavior flag|explain_not_flag, penalized_claims, key_numbers). Chấm bằng J8 ở G4.",
    "routing_trap": "routing_trap=true: từ khoá giống miền kia nhưng phải dùng đúng tool (B38 hỏi quy định dù nhắc 'nghị quyết'; A32/B40 hỏi hồ sơ dù dùng ngôn ngữ pháp lý).",
    "kb_page": "KB (15 file md) mọi chunk page_number=1 => page=null.",
}


def sort_key(q: dict[str, Any]) -> tuple[int, int]:
    return ("ABCDE".index(q["group"]), int(re.sub(r"\D", "", q["id"])))


def build(no_db: bool) -> dict[str, Any]:
    base = json.loads(gl.BASE_PATH.read_text(encoding="utf-8"))
    snapshot = json.loads(gl.SNAPSHOT_PATH.read_text(encoding="utf-8")) if gl.SNAPSHOT_PATH.exists() else {}
    corpus = None if no_db else asyncio.run(dl.load_corpus())
    rs = Resolver(corpus, snapshot)
    report: dict[str, Any] = {}

    qs = {q["id"]: copy.deepcopy(q) for q in base["questions"]}
    gq.patch_old(qs)
    all_q = list(qs.values()) + gq.new_questions()
    all_q.sort(key=sort_key)
    ids = [q["id"] for q in all_q]
    assert len(ids) == len(set(ids)), "id trùng"

    fact_sheet = build_fact_sheet(base["fact_sheet"])
    for q in all_q:
        specs = q.pop("_evid")
        q["gold_evidence"] = [build_evidence(q["id"], s, rs, report) for s in specs]
        fix_calc(q)
        for ref in q.get("fact_refs", []):
            assert ref in fact_sheet, f"{q['id']}: fact_ref '{ref}' không có trong fact_sheet"
        if q["group"] != "D" and not q["gold_facts"]:
            raise SystemExit(f"{q['id']}: thiếu gold_facts")
        # dọn khoá phụ trợ rỗng
        q.pop("synthetic", None) if not q.get("synthetic") else None
        q.pop("routing_trap", None) if not q.get("routing_trap") else None
        if not q.get("expected_findings"):
            q.pop("expected_findings", None)

    ws_cids = [d["cid"] for d in gl.DOCS.values() if d["scope"] == "workspace"]
    ref = copy.deepcopy(base["workspace_ref"])
    ref["content_ids"] = ws_cids
    ref["documents"] = build_documents()
    golden = {
        "dataset_version": gl.VERSION,
        "created_at": "2026-12-02",
        "conventions": CONVENTIONS,
        "workspace_ref": ref,
        "fact_sheet": fact_sheet,
        "questions": all_q,
    }
    if corpus is not None:
        gl.SNAPSHOT_PATH.write_text(json.dumps(rs.new_snapshot, ensure_ascii=False, indent=1), encoding="utf-8")
    report["total_questions"] = len(all_q)
    report["by_group"] = {g: sum(1 for q in all_q if q["group"] == g) for g in "ABCDE"}
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return golden


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-db", action="store_true", help="dùng locations_snapshot.json thay vì quét DB")
    ap.add_argument("--out", default=str(gl.OUT_PATH))
    args = ap.parse_args()
    golden = build(args.no_db)
    GoldenDataset.model_validate(golden)  # fail sớm nếu sai schema
    Path(args.out).write_text(json.dumps(golden, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] golden v{gl.VERSION}: {len(golden['questions'])} câu -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
