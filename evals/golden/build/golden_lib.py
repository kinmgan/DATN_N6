"""Thư viện dựng golden v2.0.0: danh sách tài liệu, helper dựng câu hỏi/fact/evidence, số liệu gốc (Decimal).

Dùng bởi `build_golden.py` (script sinh golden) và `make_review_checklist.py`. Không chạy trực tiếp."""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

BUILD_DIR = Path(__file__).resolve().parent
REPO_ROOT = BUILD_DIR.parents[2]
GOLDEN_DIR = REPO_ROOT / "evals" / "golden"
BASE_PATH = GOLDEN_DIR / "golden_set.v1.1.0.json"
OUT_PATH = GOLDEN_DIR / "golden_set.json"
SNAPSHOT_PATH = BUILD_DIR / "locations_snapshot.json"
for p in (REPO_ROOT, BUILD_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from evals.validate import safe_eval_decimal  # noqa: E402

D = Decimal
VERSION = "2.0.0"
CRED = "evals/credit-application/DHC"

# ---------------------------------------------------------------------------
# Tài liệu (13 hồ sơ DHC + 15 KB). content_id ổn định theo content_hash (G1).
# ---------------------------------------------------------------------------
# key -> dict(cid, scope, title, doc_type, pages, hint, note, file, synthetic)
DOCS: dict[str, dict[str, Any]] = {
    "bctn_2025": dict(
        cid="d6265d84-66d3-40a0-9e33-5c813ac7a90d", scope="workspace", pages=107, title="Báo cáo thường niên 2025 - DHC",
        doc_type="báo cáo thường niên", hint="DHC_annual_report_2025_company_final",
        note="Hybrid: trang 1-71 text layer, 72-106 ảnh scan BCTC; số trang in = số trang PDF",
        file=f"{CRED}/02_annual_reports/DHC_annual_report_2025_company_final.pdf"),
    "bctc_hn_2025": dict(
        cid="02aab98d-a233-43ba-83f2-724e1de99955", scope="workspace", pages=41, title="Báo cáo tài chính hợp nhất kiểm toán 2025 - DHC",
        doc_type="báo cáo tài chính", hint="DHC_audited_financial_statements_2025_consolidated_final",
        note="HỢP NHẤT, kiểm toán EY; scan toàn bộ; trang 30 (TM 22 Vay) xoay ngang 90°; page = số trang PDF, số in = PDF − 3",
        file=f"{CRED}/01_financial_statements/FY2025/DHC_audited_financial_statements_2025_consolidated_final.pdf"),
    "bctc_hn_2024": dict(
        cid="2d7dada7-4175-4d7c-a14e-afbcedab33bf", scope="workspace", pages=40, title="Báo cáo tài chính hợp nhất kiểm toán 2024 - DHC",
        doc_type="báo cáo tài chính", hint="DHC_audited_financial_statements_2024_consolidated_final",
        note="HỢP NHẤT, kiểm toán; page = số trang PDF",
        file=f"{CRED}/01_financial_statements/FY2024/DHC_audited_financial_statements_2024_consolidated_final.pdf"),
    "bctc_6t_2026": dict(
        cid="8a9ab589-1081-4b66-87e6-5012eb10ec91", scope="workspace", pages=40, title="Báo cáo tài chính riêng 6 tháng 2026 (soát xét) - DHC",
        doc_type="báo cáo tài chính", hint="DHC_Baocaotaichinh_6T_2026_Soatxet_Congtyme",
        note=("BCTC RIÊNG (công ty mẹ) giữa niên độ 6T/2026, soát xét, lập 28/08/2026; page = số trang PDF, số in = PDF − 2. "
              "PDF tr.7-10 (B01a/B02a/B03a), 22, 24, 30, 31 là bản phiên âm LLM vision (có dấu); các trang còn lại OCR Paddle "
              "không dấu (chữ số nguyên vẹn) => evidence ở các trang đó chỉ dùng chuỗi số. TM20 = vay ngắn hạn (PDF tr.30), "
              "TM21 = vốn chủ sở hữu (tr.31), TM22.2 = doanh thu tài chính (tr.33), TM24 = chi phí tài chính (tr.33), "
              "TM29 = bên liên quan (tr.36), TM33 = sự kiện sau kỳ (tr.38)"),
        file=f"{CRED}/01_financial_statements/FY0.5-2026/DHC_Baocaotaichinh_6T_2026_Soatxet_Congtyme.pdf"),
    "dkkd_lan_24": dict(
        cid="ed73667d-489a-422f-8365-64196cfce79c", scope="workspace", pages=4, title="Giấy chứng nhận đăng ký doanh nghiệp lần 24 - DHC",
        doc_type="giấy phép ĐKKD", hint="DHC_Giay_chung_nhan_dang_ky_doanh_nghiep_lan_24",
        note=("Trang 1-2 CBTT (ảnh), trang 3 GCN tiếng Việt (text layer lỗi font), trang 4 bản tiếng Anh; "
              "trường 'Số định danh cá nhân' của người đại diện ĐỂ TRỐNG trong dữ liệu đã nạp"),
        file=f"{CRED}/00_registry/DHC_Giay_chung_nhan_dang_ky_doanh_nghiep_lan_24_2026-07-22.pdf"),
    "nq13_chuyen_nhuong_ggl": dict(
        cid="532be53c-1c9e-4f56-9596-cbe5bbaf8191", scope="workspace", pages=4, title="NQ HĐQT số 13 - nhận chuyển nhượng cổ phần Giấy Giao Long",
        doc_type="nghị quyết HĐQT", hint="dhc-nghi-quyet-h-qt-ve-viec-nhan-chuyen-nhuong-co-phan-cong-ty-co-phan-giay-giao-long",
        note="scan", file=f"{CRED}/03_ownership_subsidiary/dhc-nghi-quyet-h-qt-ve-viec-nhan-chuyen-nhuong-co-phan-cong-ty-co-phan-giay-giao-long-0.pdf"),
    "nq14_chuyen_doi_ggl": dict(
        cid="95529159-e1f2-4ced-9dc8-d1acc1693c5b", scope="workspace", pages=5, title="NQ HĐQT số 14 - chuyển đổi Công ty CP Giấy Giao Long",
        doc_type="nghị quyết HĐQT", hint="dhc-nghi-quyet-h-qt-ve-viec-chuyen-doi-cong-ty-co-phan-giay-giao-long",
        note="scan", file=f"{CRED}/03_ownership_subsidiary/dhc-nghi-quyet-h-qt-ve-viec-chuyen-doi-cong-ty-co-phan-giay-giao-long-0.pdf"),
    "nq21_gop_von_ggl": dict(
        cid="f5f6fca0-5b37-4d7a-8e35-a67aaa64c393", scope="workspace", pages=3, title="NQ HĐQT số 21 - góp thêm vốn vào Công ty TNHH Giấy Giao Long",
        doc_type="nghị quyết HĐQT", hint="dhc-nghi-quyet-h-qt-ve-viec-gop-them-von-vao-cong-ty-tnhh-giay-giao-long",
        note="scan", file=f"{CRED}/03_ownership_subsidiary/dhc-nghi-quyet-h-qt-ve-viec-gop-them-von-vao-cong-ty-tnhh-giay-giao-long-0.pdf"),
    "nq16_bidv": dict(
        cid="1d70c0d2-bc1a-4c8b-aad1-1de1ba242ccc", scope="workspace", pages=3, title="Nghị quyết HĐQT số 16/NQ-HĐQT về vay vốn BIDV - DHC",
        doc_type="nghị quyết HĐQT", hint="20250429_dhc_nq_16_ve_viec_vay_von_bidv",
        note="29/04/2025; PDF tr.1 công văn CBTT (49/CV-CTĐH), tr.2-3 nghị quyết; phiên âm LLM vision",
        file=f"{CRED}/nghi quyet vay von/20250429_20250429___dhc___nq_16_ve_viec_vay_von_bidv.pdf"),
    "nq41_vcb_tien_giang": dict(
        cid="bb62218e-1232-4ab1-8063-59fadacee652", scope="workspace", pages=6, title="Nghị quyết HĐQT số 41/NQ-HĐQT về vay vốn Vietcombank Tiền Giang - DHC",
        doc_type="nghị quyết HĐQT", hint="20251015_dhc_nq_41_ve_viec_vay_von_vcb_tien_giang",
        note="15/10/2025; PDF tr.1-2 CBTT, tr.3-6 nghị quyết; phiên âm LLM vision",
        file=f"{CRED}/nghi quyet vay von/20251015___dhc___nq_41_ve_viec_vay_von_vcb_tien_giang.pdf"),
    "nq27_vietinbank": dict(
        cid="10483d19-e6f3-4e9d-8596-d0f7e581b8e9", scope="workspace", pages=4, title="Nghị quyết HĐQT số 27/NQ-HĐQT về vay vốn VietinBank Bến Tre - DHC",
        doc_type="nghị quyết HĐQT", hint="20260526_dhc_nq_27_vay_von_vietinbank_ben_tre",
        note="26/05/2026; PDF tr.1-2 CBTT (27/TB-CTĐH), tr.3-4 nghị quyết; phiên âm LLM vision. Điều 2 KHÔNG nêu '200 tỷ phải thu + 100 tỷ tồn kho'",
        file=f"{CRED}/nghi quyet vay von/20260526___dhc___nq_27_vay_von_vietinbank_ben_tre.pdf"),
    "dhdcd_2026": dict(
        cid="0e2122ba-a62c-4b85-a460-b89140ddb972", scope="workspace", pages=15, title="Tài liệu ĐHĐCĐ thường niên 2026 - DHC",
        doc_type="tài liệu ĐHĐCĐ", hint="DHCD2026",
        note="ĐHĐCĐ thường niên 2026 (24/04/2026); page = số trang PDF, số in = PDF − 2 (tr.3-9), báo cáo SXKD tr.10-15 không đánh số; phiên âm LLM vision",
        file=f"{CRED}/nghi quyet vay von/DHCD2026.pdf"),
    "phuong_an_vay": dict(
        cid="e2a1cae1-2d72-4d39-b2bd-99e752fc4a11", scope="workspace", pages=None, title="Giấy đề nghị vay vốn kiêm phương án trả nợ - VietinBank Bến Tre 09/2026 - DHC",
        doc_type="phương án vay vốn", hint="DHC_Giay_de_nghi_vay_von_kiem_phuong_an_VietinBank_BenTre_092026", synthetic=True,
        note=("SYNTHETIC (DOCX lập 08/09/2026; 27 trường REAL, 7 DERIVED, 5 SYNTHETIC); page = null (D5), evidence dùng must_contain đặc trưng; "
              "bảng Phụ lục 1 là các chunk riêng. File provenance.json là đáp án, KHÔNG nạp DB"),
        file=f"{CRED}/phuong an su dung von/DHC_Giay_de_nghi_vay_von_kiem_phuong_an_VietinBank_BenTre_092026.docx"),
}
_KB = [
    ("kb_L01", "ad6147ab-a781-4431-a085-60b4ae340804", "L01 - Thông tư 39/2016/TT-NHNN về hoạt động cho vay (bản hợp nhất)", "01_statutory_law/L01_TT39_cho_vay.md", False),
    ("kb_L02", "5203a567-2f2a-40c0-8c38-57d214c6d888", "L02 - Luật Các tổ chức tín dụng 2024 (32/2024/QH15) - trích lọc", "01_statutory_law/L02_Luat_TCTD_2024_extract.md", False),
    ("kb_L03", "773a14cb-0aa0-4048-8770-4b46cbaa3289", "L03 - Luật Doanh nghiệp 2020 - trích lọc", "01_statutory_law/L03_Luat_DN_2020_extract.md", False),
    ("kb_L04", "f8e0220b-ddce-4049-ac79-8227d56e123b", "L04 - Thông tư 31/2024/TT-NHNN về phân loại tài sản có", "01_statutory_law/L04_TT31_phan_loai_no.md", False),
    ("kb_L05", "2b38bd46-5c41-4524-bd3a-6dab12b35dac", "L05 - Thông tư 15/2023/TT-NHNN về thông tin tín dụng", "01_statutory_law/L05_TT15_CIC.md", False),
    ("kb_L06", "1be9cbf8-6ad7-401a-bd13-226fb83477a0", "L06 - NĐ 21/2021 & NĐ 99/2022 - tài sản bảo đảm", "01_statutory_law/L06_ND21_ND99_TSBD_extract.md", False),
    ("kb_P01", "9c0c4b0a-9ca8-41c9-b9ee-57eb4ce88eb7", "P01 - DemoBank - Chính sách cấp tín dụng doanh nghiệp (SYNTHETIC)", "02_synthetic_policy/P01_DemoBank_Credit_Policy.md", True),
    ("kb_P02", "7b26a1ea-d399-4b68-b43a-784fca228e5d", "P02 - DemoBank - Chính sách tài sản bảo đảm (SYNTHETIC)", "02_synthetic_policy/P02_DemoBank_Collateral_Policy.md", True),
    ("kb_M01", "aacde4c7-f642-4e78-84a7-b36b324bd27d", "M01 - Playbook pháp lý & nhóm khách hàng liên quan", "03_methodology_playbooks/M01_Playbook_PhapLy_va_NhomLienQuan.md", False),
    ("kb_M02", "f323005b-abf2-412a-a579-62831bf52664", "M02 - Playbook CIC & exposure", "03_methodology_playbooks/M02_Playbook_CIC_va_Exposure.md", False),
    ("kb_M03", "81df928b-9300-4cae-9680-d9e5b8675e74", "M03 - Playbook phân tích BCTC", "03_methodology_playbooks/M03_Playbook_PhanTich_BCTC.md", False),
    ("kb_M04", "d44b0baf-e11b-4eeb-b966-93e9f325716f", "M04 - Playbook phương án kinh doanh, nhu cầu vốn & nguồn trả nợ", "03_methodology_playbooks/M04_Playbook_PhuongAnKD_va_DongTien.md", False),
    ("kb_M05", "175a1a9c-c051-4498-ada6-c86843e6d54d", "M05 - Playbook xử lý mâu thuẫn chứng từ & Credit Proposal", "03_methodology_playbooks/M05_Playbook_XuLy_MauThuan_va_Proposal.md", False),
    ("kb_R01", "720553b2-b444-4644-91e5-919d19c5227f", "R01 - Bảng tra tài khoản kế toán TT200", "04_reference_schemas/R01_VAS_TT200_Key_Accounts.md", False),
    ("kb_R02", "29d58b93-e84b-469e-8e4b-e7adc3cbbf41", "R02 - Từ điển thuật ngữ ngân hàng & ngữ nghĩa nguồn dữ liệu", "04_reference_schemas/R02_Banking_Glossary_and_Source_Semantics.md", False),
]
for _k, _cid, _title, _path, _syn in _KB:
    DOCS[_k] = dict(
        cid=_cid, scope="knowledge", pages=None, title=_title, doc_type="knowledge", hint=_path.rsplit("/", 1)[-1].removesuffix(".md"),
        note="Markdown, mọi chunk page_number=1 => page=null (D5)", file=f"knowledge_base/{_path}", synthetic=_syn)
CID2KEY = {d["cid"]: k for k, d in DOCS.items()}
SYNTHETIC_DOCS = {k for k, d in DOCS.items() if d.get("synthetic")}


# ---------------------------------------------------------------------------
# Helpers dựng câu hỏi
# ---------------------------------------------------------------------------
def dnum(expr: str) -> Decimal:
    return safe_eval_decimal(expr)


def vnd(x: Decimal | int) -> str:
    """3631039418696 -> '3.631.039.418.696'."""
    return f"{int(Decimal(x).to_integral_value()):,}".replace(",", ".")


def ty(x: Decimal | int | float, nd: int = 2) -> str:
    """Đồng -> tỷ đồng định dạng VN ('1.632,71')."""
    v = (Decimal(str(x)) / Decimal(10) ** 9).quantize(Decimal(10) ** -nd)
    s = f"{v:,.{nd}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def pct(x: Decimal | float, nd: int = 2) -> str:
    v = Decimal(str(x)).quantize(Decimal(10) ** -nd)
    return f"{v}".replace(".", ",") + "%"


def _num_value(v: Any, unit: str) -> int | float:
    """Chuẩn hoá về độ chính xác hiển thị: VND -> đồng nguyên; % -> 2 chữ số thập phân; ratio -> 4."""
    d = Decimal(str(v))
    if unit == "VND":
        return int(d.quantize(Decimal(1)))
    if unit in ("count", "days") and d == d.to_integral_value():
        return int(d)
    if unit == "%":
        d = d.quantize(Decimal("0.01"))
    elif unit == "ratio":
        d = d.quantize(Decimal("0.0001"))
    return float(d.normalize())


def N(value: Any, unit: str, anchors: list[str], tol: float = 0.005, **extra: Any) -> dict[str, Any]:
    out: dict[str, Any] = {"value": _num_value(value, unit), "unit": unit, "tolerance": tol, "anchors": anchors}
    out.update(extra)
    return out


def F(fid: str, text: str, num: dict[str, Any] | None = None, any_: list[str] | None = None, all_: list[str] | None = None,
      required: bool = True, synthetic: bool = False) -> dict[str, Any]:
    d: dict[str, Any] = {"id": fid, "text": text, "numeric": num, "keywords_any": any_ or [], "keywords_all": all_ or [], "required": required}
    if synthetic:
        d["synthetic"] = True
    return d


def EV(eid: str, source: str, all_: list[str] | None = None, any_: list[str] | None = None, docs: list[str] | None = None,
       article: str | None = None, field: str | None = None, expect: list[str] | None = None, first: list[str] | None = None) -> dict[str, Any]:
    return {"id": eid, "source": source, "all": all_ or [], "any": any_ or [], "docs": docs, "article": article,
            "field": field, "expect": expect, "first": first}


def CALC(expr: str, tol: float = 0.005) -> dict[str, Any]:
    return {"expression": expr, "expected": 0.0, "tolerance": tol}


def FINDING(fid: str, severity: str, title: str, pass_criteria: str, evidence: list[str], key_numbers: list[dict[str, Any]] | None = None,
            behavior: str = "flag", penalized: list[str] | None = None, synthetic: bool = False) -> dict[str, Any]:
    return {"id": fid, "severity": severity, "title": title, "pass_criteria": pass_criteria, "expected_behavior": behavior,
            "penalized_claims": penalized or [], "key_numbers": key_numbers or [], "evidence": evidence, "synthetic": synthetic}


def Q(qid: str, group: str, question: str, difficulty: str, intent: str, tools: list[str], gold_answer: str, facts: list[dict[str, Any]],
      evid: list[dict[str, Any]], calcs: list[dict[str, Any]] | None = None, **kw: Any) -> dict[str, Any]:
    q: dict[str, Any] = {
        "id": qid, "group": group, "question": question, "difficulty": difficulty, "expected_intent": intent,
        "expected_tools": tools, "optional_tools": kw.pop("optional", []), "forbidden_tools": kw.pop("forbidden", []),
        "gold_answer": gold_answer, "gold_facts": facts, "_evid": evid, "calc": calcs or [],
        "should_refuse": kw.pop("should_refuse", False), "refusal_type": kw.pop("refusal_type", None),
        "forbidden": kw.pop("forbidden_text", []), "max_steps_hint": kw.pop("steps", 4), "fact_refs": kw.pop("fact_refs", []),
        "notes": kw.pop("notes", ""),
    }
    q.update(kw)
    return q


# ---------------------------------------------------------------------------
# Neo thực thể/mốc cho 67 fact số của v1.1 (G4.2: numeric.anchors, any-of trong cửa sổ ± N từ)
# ---------------------------------------------------------------------------
ANCHORS: dict[str, list[str]] = {
    "A01.f1": ["doanh thu thuần", "2025"], "A01.f2": ["lợi nhuận sau thuế", "2025"],
    "A01.f3": ["doanh thu thuần", "so với 2024"], "A01.f4": ["lợi nhuận sau thuế", "so với 2024"],
    "A02.f1": ["vốn điều lệ", "31/12/2025", "báo cáo thường niên"], "A02.f2": ["vốn điều lệ", "lần 24", "đăng ký doanh nghiệp"],
    "A02.f3": ["tổng số cổ phần", "cổ phần", "lần 24"],
    "A03.f1": ["tổng tài sản", "2025"], "A03.f2": ["tài sản ngắn hạn", "2025"], "A03.f3": ["tài sản dài hạn", "2025"],
    "A03.f4": ["tài sản ngắn hạn", "tỷ trọng"],
    "A04.f1": ["tổng nợ phải trả", "2025"], "A04.f3": ["nợ dài hạn", "2024"],
    "A05.f1": ["Giao Long", "vốn điều lệ"], "A05.f3": ["tổng mức đầu tư"], "A05.f4": ["hợp đồng đã ký", "giá trị hợp đồng"],
    "A07.f2": ["Lê Bá Phương", "cổ phiếu"], "A07.f3": ["cổ đông lớn", "tổng"],
    "A08.f1": ["doanh thu bán thành phẩm", "2025"], "A08.f2": ["tổng doanh thu", "kế hoạch 2026", "báo cáo thường niên"],
    "A08.f3": ["lợi nhuận sau thuế", "kế hoạch 2026", "báo cáo thường niên"],
    "B10.f1": ["nhóm nợ", "CIC"], "B10.f2": ["điểm tín dụng", "CIC"], "B10.f3": ["tổng dư nợ", "CIC"],
    "B11.f1": ["BIDV"], "B11.f2": ["Vietcombank", "Tiền Giang"], "B11.f3": ["VietinBank"], "B11.f4": ["tra cứu", "60 ngày"],
    "B12.f1": ["CASA", "số dư"], "B12.f2": ["doanh số ghi Có", "12 tháng"], "B13.f2": ["quá hạn", "T24"],
    "B15.f1": ["một khách hàng", "vốn tự có"], "B15.f2": ["người có liên quan", "vốn tự có"],
    "C16.f1": ["tăng", "vốn điều lệ", "đợt 1"], "C16.f2": ["tỷ lệ tăng", "đợt 1"], "C16.f3": ["đợt 2", "lần 24"],
    "C16.f4": ["tổng mức tăng", "so với 2023"], "C16.f5": ["tổng", "so với 2023"],
    "C17.f1": ["tổng", "dư nợ", "vay ngắn hạn"], "C17.f2": ["BIDV"], "C17.f6": ["Vietcombank", "Tiền Giang"], "C17.f7": ["VietinBank"],
    "C17.f3": ["nợ ngắn hạn", "chiếm", "tỷ trọng"],
    "C18.f1": ["doanh số ghi Có", "tỷ lệ", "doanh thu thuần"], "C18.f2": ["doanh số ghi Có", "12 tháng"],
    "C19.f1": ["hệ số thanh toán ngắn hạn", "2025"], "C19.f2": ["hệ số thanh toán ngắn hạn", "2024"],
    "C20.f1": ["biên lợi nhuận", "lợi nhuận sau thuế", "2025"], "C20.f2": ["tăng trưởng", "lợi nhuận sau thuế"],
    "C21.f1": ["vốn chủ sở hữu"], "C21.f2": ["Nợ/Vốn chủ sở hữu", "D/E"], "C21.f3": ["Nợ/Tổng tài sản"],
    "C23.f1": ["tổng mức đầu tư", "tổng tài sản"], "C23.f2": ["hợp đồng đã ký", "tổng tài sản"],
    "C23.f3": ["tổng mức đầu tư", "vốn chủ sở hữu"], "C23.f4": ["cam kết", "chi phí đầu tư"],
    "C25.f1": ["vốn điều lệ", "lần 24"], "C25.f2": ["doanh thu thuần", "2025"], "C25.f6": ["lợi nhuận sau thuế", "2025"],
    "C25.f3": ["Nợ/VCSH", "Nợ/Vốn chủ sở hữu"], "C25.f4": ["dư nợ", "CIC"],
}

# evidence của câu cũ chỉ hợp lệ ở một số tài liệu (chuỗi không đặc trưng nếu quét toàn corpus)
OLD_EV_DOCS: dict[tuple[str, str], list[str]] = {
    ("A02", "e2"): ["dkkd_lan_24"], ("A07", "e2"): ["dkkd_lan_24"], ("C16", "e2"): ["dkkd_lan_24"], ("C25", "e1"): ["dkkd_lan_24"],
    # ý kiến kiểm toán phải là của BCTC HN NĂM 2025 (không nhận ý kiến kiểm toán 2024 cùng cụm từ)
    ("C25", "e3"): ["bctc_hn_2025", "bctn_2025"],
}

CIC_NOTE = ("CIC seed (seed/cic/credit_reports.json) có kỳ báo cáo 31/12/2025 với tổng dư nợ 917.580.568.886 = số HỢP NHẤT TM22 BCTC HN 2025 "
            "(còn số của công ty mẹ 31/12/2025 là 872.155.372.117; 30/06/2026 là 1.035.933.042.412). Seed CHƯA cập nhật theo D4 nên câu hỏi neo mốc CIC 31/12/2025.")


# ---------------------------------------------------------------------------
# Số liệu gốc (BCTC riêng 6T/2026, phương án DOCX, ĐHĐCĐ 2026) dùng để tính các đáp án suy diễn
# ---------------------------------------------------------------------------
DTT_6T = D(1833780142228)
GV_6T = D(1388562157281)
CPBH_6T = D(51388354684)
CPQL_6T = D(35238572796)
KHAUHAO_6T = D(50401358117)
LAIVAY_6T = D(26993410299)
LAI_TG_6T = D(26265631348)
GOP_6T25_DTT = D(1571376727977)
GOP_6T26 = D(445217984947)
GOP_6T25 = D(219980482093)
TSNH_0 = D(1986738502724)
TSNH_1 = D(2216031066451)
NNH = D(1445177661828)
VAY_6T = D(1035933042412)
VAY_VCB, VAY_BIDV, VAY_VTB, VAY_HSBC = D(335196564308), D(284076299302), D(216777906235), D(199882272567)
TIEN = D(148185978129)
DTTC_NH = D(855683847999)
CPQL_NEED = "1632707859078"  # chỉ để doc; giá trị thật tính bằng NEED_EXPR
NEED_EXPR = ("((1388562157281 + 51388354684 + 35238572796 - 50401358117) * 2) / "
             "((1833780142228 * 2) / ((1986738502724 + 2216031066451) / 2))")
LIMIT_EXPR = f"({NEED_EXPR}) - (2216031066451 - 1445177661828) - (335196564308 + 284076299302 + 199882272567)"
NEED = dnum(NEED_EXPR)
VLDR = TSNH_1 - NNH
OTHER_BANKS = VAY_VCB + VAY_BIDV + VAY_HSBC
LIMIT_FORMULA = dnum(LIMIT_EXPR)
GAP_390 = D(390000000000) - LIMIT_FORMULA
NET_DEBT = VAY_6T - (TIEN + DTTC_NH)
CASH_INV = TIEN + DTTC_NH
