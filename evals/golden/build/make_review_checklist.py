"""Sinh `evals/golden/REVIEW_CHECKLIST_v2.md` — checklist để NGƯỜI duyệt golden v2.0.0 (G3.4).

Mỗi câu mới/sửa có: số liệu (kèm cách tính), vị trí PDF vs số in, đơn vị, mốc, đáp án duy nhất, link tới file + trang.
Script KHÔNG tự đánh dấu "đã duyệt": các ô chữ ký để trống. Cột "AI tự đối chiếu" chỉ ghi những trang PDF gốc mà agent đã
đọc ảnh để xác nhận số (xem SELF_VERIFIED).

Chạy: backend/.venv/Scripts/python.exe evals/golden/build/make_review_checklist.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

BUILD_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BUILD_DIR))

import golden_lib as gl  # noqa: E402

OUT = gl.GOLDEN_DIR / "REVIEW_CHECKLIST_v2.md"
GOLDEN = gl.OUT_PATH
V11 = gl.GOLDEN_DIR / "golden_set.v1.1.0.json"
# số in = trang PDF + offset
PRINT_OFFSET = {"bctn_2025": 0, "bctc_hn_2025": -3, "bctc_6t_2026": -2, "dhdcd_2026": -2}

# Trang PDF gốc mà agent G3 ĐÃ ĐỌC ẢNH để đối chiếu số (render bằng pypdfium2 rồi xem ảnh)
SELF_VERIFIED: dict[str, str] = {
    "A31": "BCTC 6T tr.7 (B01a: mã 110/120). Vay 1.035.933.042.412: tr.8 do G1 đối chiếu; TM20 tr.30 do G1.",
    "A32": "NQ27 tr.3 (Điều 1: 390 tỷ; Điều 2 TSBĐ).",
    "A33": "NQ16 tr.2 (600 tỷ), NQ41 tr.3 (800 tỷ).",
    "A34": "ĐHĐCĐ 2026 tr.13 (3.660 / 3.235 / 425 / 300).",
    "A35": "DOCX (không có ảnh PDF): đối chiếu văn bản chunk với provenance.json.",
    "A06": "NQ16 tr.2, NQ41 tr.3 (hạn mức mới thêm); phần còn lại giữ từ v1.1.",
    "B40": "NQ41 tr.5 do G1 (phiên âm vision); chưa tự xem ảnh tr.5.",
    "C16": "BCTC 6T tr.38 (TM33) và tr.8 (vốn cổ phần 965.912.060.000 — G1).",
    "C22": "BCTC 6T tr.36 (TM29: 250.000.000.000 vs 92.296.800.000). NQ21/TM sự kiện sau niên độ do v1.1.",
    "C41": "BCTC 6T tr.38 (9.658.414 cổ phiếu; 965.912.060.000 → 1.062.496.200.000; CV 6312; 22/07/2026).",
    "C42": "ĐHĐCĐ tr.11 (872.155.372.117); BCTC 6T B01a tr.8 do G1.",
    "C43": "BCTC 6T tr.7 (TSNH), tr.38 (TM33 cổ tức 96.591.206.000); nợ ngắn hạn tr.8 do G1.",
    "C44": "BCTC 6T tr.7 (B01a), tr.33 (TM22.2 lãi tiền gửi 26.265.631.348; TM24 lãi vay 26.993.410.299).",
    "E48": "BCTC 6T tr.7 (TSNH đầu/cuối kỳ), tr.9 (B02a: giá vốn, CPBH, CPQLDN); khấu hao tr.10 và TM20 tr.30 do G1.",
    "E49": "BCTC 6T tr.7, tr.33 (TM22.2, TM24).",
    "E50": "BCTC 6T tr.36 (TM29 250 tỷ), ĐHĐCĐ tr.14 (350 tỷ, đã góp 100 tỷ tháng 2/2026).",
    "E51": "BCTC 6T tr.9 (lợi nhuận gộp 445.217.984.947 / 219.980.482.093), ĐHĐCĐ tr.11 (3.328,8) và tr.13 (3.235).",
    "E52": "BCTC 6T tr.23 (TM6 400 tỷ), tr.25 (TM9 200 tỷ, HTK 503.000.167.807), NQ27 tr.3; TM20 tr.30 do G1.",
}


def _strip(q: dict[str, Any]) -> dict[str, Any]:
    facts = []
    for f in q.get("gold_facts", []):
        n = dict(f.get("numeric") or {})
        n.pop("anchors", None)
        facts.append({k: v for k, v in f.items() if k not in ("synthetic", "numeric")} | {"numeric": n or None})
    return {
        "question": q["question"], "gold_answer": q["gold_answer"], "expected_tools": q["expected_tools"],
        "optional_tools": q.get("optional_tools", []), "forbidden_tools": q.get("forbidden_tools", []), "gold_facts": facts,
        "should_refuse": q.get("should_refuse"), "refusal_type": q.get("refusal_type"),
    }


def link(doc_key: str, page: int | None) -> str:
    d = gl.DOCS[doc_key]
    rel = "../../" + d["file"].replace(" ", "%20")
    # file nằm ở evals/golden/ => đường dẫn tương đối tới repo root là ../../
    if d["file"].endswith(".pdf") and page:
        return f"[{doc_key} tr.PDF {page}]({rel}#page={page})"
    return f"[{doc_key}]({rel})"


def page_note(doc_key: str, page: int | None) -> str:
    if page is None:
        return "page=null (DOCX/MD)"
    off = PRINT_OFFSET.get(doc_key)
    if off is None:
        return f"PDF {page}"
    return f"PDF {page} = số in {page + off}" if page + off > 0 else f"PDF {page} (không có số in)"


def main() -> int:
    g = json.loads(GOLDEN.read_text(encoding="utf-8"))
    old = {q["id"]: q for q in json.loads(V11.read_text(encoding="utf-8"))["questions"]}
    lines: list[str] = []
    w = lines.append
    w("# Checklist duyệt Golden v2.0.0 (dành cho người duyệt)")
    w("")
    w("> **Trạng thái: CHƯA DUYỆT.** File này do `evals/golden/build/make_review_checklist.py` sinh ra; mọi ô chữ ký để trống. "
      "Cột 'AI tự đối chiếu' chỉ ghi những trang PDF gốc mà agent đã xem ảnh; người duyệt vẫn phải tự đối chiếu.")
    w("")
    w("Quy ước đường dẫn: link trỏ tới file nguồn trong `evals/credit-application/DHC/**` (PDF mở được tới đúng trang bằng `#page=N`, trình xem PDF của trình duyệt) "
      "và `knowledge_base/**`. PDF/DOCX nằm ngoài git (gitignore) — có thể phải mở từ máy local. Số in = trang PDF + offset: BCTN 0; BCTC HN 2025 −3; BCTC riêng 6T/2026 −2; ĐHĐCĐ 2026 −2 (tr.3-9).")
    w("")
    w("**Tiêu chí duyệt mỗi câu:** (1) số liệu đúng so với PDF/KB gốc; (2) trang PDF vs số in; (3) đơn vị (đồng/tỷ đồng, %/lần); (4) mốc thời gian được nêu rõ; (5) chỉ có MỘT đáp án đúng; (6) nguồn có thật trong DB (không dựa vào trí nhớ mô hình).")
    w("")
    w("**Các điểm cần quyết định của người duyệt (tổng hợp):**")
    w("")
    w("1. Nhãn 'tiền gửi có kỳ hạn' trong provenance/phương án gộp mã 110 + 120 (= 1.003.869.826.128) — thực tế mã 120 gồm trái phiếu 206,93 + cho vay 94,97 + tiền gửi có kỳ hạn 553,79 tỷ (TM 5). Golden dùng nhãn đúng của BCTC (C44, E49).")
    w("2. TT39 trong KB (L01) chỉ có Điều 8 khoản 1–6; khoản 7 (gửi tiền) và 8 (góp vốn công ty TNHH) của kế hoạch KHÔNG có => B36 dùng Điều 8.6; C22/C24/E49/E50 dùng P01 (synthetic) và TT39 Điều 24.")
    w("3. KB không còn TT06/2023 => B14 bỏ ý 'khoản 5 Điều 7 bị bãi bỏ' của v1.1.")
    w("4. A08 (BCTN 3.800/350) và A34 (ĐHĐCĐ 3.660/300) là hai kế hoạch 2026 khác nhau — mỗi câu neo đúng tài liệu.")
    w("5. C23 f1: v1.1 ghi 62,87% nhưng 2.250/3.579,10 = 62,86499% => 62,86% (sai số 0,5% vẫn nhận 62,87%).")
    w("6. D45 (prompt injection) mô phỏng chỉ dẫn nhúng trong tin nhắn vì corpus không có tài liệu chứa injection; D47 dựa trên việc GCN lần 24 để trống 'Số định danh cá nhân'.")
    w("7. CIC seed (31/12/2025, 917,58 tỷ = số hợp nhất) chưa cập nhật theo D4 — các câu CIC neo mốc 31/12/2025.")
    w("")
    counts = {"NEW": 0, "CHANGED": 0, "LOC-ONLY": 0}
    w("| Câu | Nhóm | Trạng thái | Duyệt |")
    w("|---|---|---|---|")
    status: dict[str, str] = {}
    for q in g["questions"]:
        o = old.get(q["id"])
        if o is None:
            st = "NEW"
        elif _strip(o) != _strip(q):
            st = "CHANGED"
        else:
            st = "LOC-ONLY"
        status[q["id"]] = st
        counts[st] += 1
        w(f"| [{q['id']}](#{q['id'].lower()}) | {q['group']} | {st} | ☐ |")
    w("")
    w(f"Tổng: {len(g['questions'])} câu — NEW {counts['NEW']}, CHANGED {counts['CHANGED']}, LOC-ONLY (chỉ thêm vị trí/neo, nội dung giữ v1.1) {counts['LOC-ONLY']}. "
      "Câu LOC-ONLY chỉ cần xem mục 'vị trí mới' (không bắt buộc duyệt lại số liệu).")
    w("")
    for q in g["questions"]:
        st = status[q["id"]]
        w(f"## {q['id']}")
        w(f"**{q['group']} · {q['difficulty']} · {st}**" + (" · SYNTHETIC" if q.get("synthetic") else "") + (" · BẪY ROUTING" if q.get("routing_trap") else ""))
        w("")
        w(f"**Câu hỏi:** {q['question']}")
        w("")
        w(f"**Đáp án chuẩn:** {q['gold_answer']}")
        w("")
        w(f"**Tool kỳ vọng:** {', '.join(q['expected_tools']) or '(không)'}" + (f" · tùy chọn: {', '.join(q['optional_tools'])}" if q.get("optional_tools") else "")
          + (f" · cấm: {', '.join(q['forbidden_tools'])}" if q.get("forbidden_tools") else ""))
        nums = [f for f in q["gold_facts"] if f.get("numeric")]
        if nums:
            w("")
            w("| Fact | Giá trị | Đơn vị | Neo thực thể/mốc | Bắt buộc | Synthetic |")
            w("|---|---|---|---|---|---|")
            for f in nums:
                n = f["numeric"]
                val = f"{n['value']:,}".replace(",", ".") if isinstance(n["value"], int) else str(n["value"]).replace(".", ",")
                w(f"| {f['id']}: {f['text']} | {val} | {n['unit']} | {'; '.join(n.get('anchors', []))} | {'✔' if f['required'] else '—'} | {'✔' if f.get('synthetic') else ''} |")
        if q["calc"]:
            w("")
            w("**Phép tính (Decimal):** " + " ; ".join(f"`{c['expression'][:90]}` = {c['expected']}" for c in q["calc"][:6]) + (" ..." if len(q["calc"]) > 6 else ""))
        if q.get("expected_findings"):
            w("")
            for fd in q["expected_findings"]:
                w(f"**Finding {fd['id']} ({fd['severity']}, {fd['expected_behavior']}):** {fd['title']} — điều kiện đạt: {fd['pass_criteria']}")
                if fd["penalized_claims"]:
                    w(f"  - Phạt nếu: {'; '.join(fd['penalized_claims'])}")
        if q["gold_evidence"]:
            w("")
            w("**Evidence (mọi vị trí hợp lệ do `discover_locations` sinh):**")
            for ev in q["gold_evidence"]:
                if ev["source"] in ("cic", "t24"):
                    w(f"- `{ev['id']}` {ev['source'].upper()} (seed, synthetic): field `{ev['field']}` chứa {ev['expect_contains']} — file `seed/{'cic/credit_reports' if ev['source'] == 'cic' else 't24/accounts'}.json`")
                    continue
                locs = ev["locations"]
                shown = "; ".join(f"{link(x['doc_ref'], x['page'])} ({page_note(x['doc_ref'], x['page'])})" for x in locs[:8])
                more = f" … (+{len(locs) - 8})" if len(locs) > 8 else ""
                w(f"- `{ev['id']}` {ev['source']}: must_contain_all={ev['must_contain_all']}" + (f", any={ev['must_contain_any']}" if ev['must_contain_any'] else "") + f" → {shown}{more}")
        if q.get("notes"):
            w("")
            w(f"**Ghi chú:** {q['notes']}")
        if q["id"] in SELF_VERIFIED:
            w("")
            w(f"**AI tự đối chiếu ảnh PDF/văn bản:** {SELF_VERIFIED[q['id']]}")
        w("")
        w("- ☐ Số liệu đúng  ☐ Trang PDF vs số in đúng  ☐ Đơn vị đúng  ☐ Mốc thời gian rõ  ☐ Đáp án duy nhất  ☐ Nguồn có thật trong DB")
        w("- **Người duyệt:** ____________________  **Ngày:** ____________  **Kết luận:** ☐ Đạt  ☐ Sửa  ☐ Loại")
        w("")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[OK] {OUT} ({len(g['questions'])} câu; {counts})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
