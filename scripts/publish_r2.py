"""Công cụ dành riêng cho Maintainer (người giữ thư mục `DATA/` và R2 Write Key):

1. Quét thư mục `DATA/` (mỗi thư mục con = 1 công ty = 1 hồ sơ vay).
2. Đẩy toàn bộ các file PDF lên Cloudflare R2 (`r2://<bucket>/<COMPANY>/...`).
3. Tự động xuất / cập nhật file manifest `seed/los/applications.json` (để commit lên Git cho đồng đội).
4. Mặc định chạy luôn `seed.py` để đồng bộ vào PostgreSQL trên máy hiện tại (trừ khi truyền `--no-db`).

Cách dùng:
  - Đẩy toàn bộ `DATA/` lên R2 + xuất `seed/los/applications.json` + nạp vào DB:
      `make publish-r2`  (hoặc `.\.venv\Scripts\python.exe scripts\publish_r2.py`)
  - Chỉ đẩy & cập nhật thêm 1 công ty mới trong `DATA/` (giữ nguyên các công ty khác trong JSON):
      `make publish-r2 c=FPT`  (hoặc `.\.venv\Scripts\python.exe scripts\publish_r2.py --company FPT`)
  - Ghi đè lại file trên R2 kể cả khi đã tồn tại:
      `make publish-r2 force=1`  (hoặc `.\.venv\Scripts\python.exe scripts\publish_r2.py --overwrite-r2`)
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import mimetypes
import re
import sys
import unicodedata
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from seed import seed_applications_from_manifest, seed_base  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.infrastructure.database import dispose_engine  # noqa: E402
from app.infrastructure.external.dms.client import R2DmsClient  # noqa: E402

SEED_NAMESPACE = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")
MANIFEST_PATH = REPO_ROOT / "seed" / "los" / "applications.json"

PRESET_COMPANIES: dict[str, dict[str, Any]] = {
    "ANV": {
        "application_id": "a0000001-0001-4001-8001-000000000001",
        "company": {
            "company_name": "Công ty Cổ phần Nam Việt (Navicorp)",
            "tax_code": "1600168736",
            "cif_code": "CIF-ANV-001",
            "charter_capital": "2666675000000.00",
            "company_type": "CP",
            "legal_representative": "Doãn Tới",
            "business_address": "19D Trần Hưng Đạo, Phường Mỹ Quý, TP. Long Xuyên, Tỉnh An Giang",
            "industry": "Chế biến và xuất khẩu thủy sản (cá tra)",
            "established_date": "1993-01-01",
        },
        "requested_amount": "150000000000.00",
        "currency": "VND",
        "loan_term_months": 12,
        "loan_purpose": "Bổ sung vốn lưu động phục vụ thu mua nguyên liệu cá tra và chế biến xuất khẩu năm 2025-2026",
        "facility_type": "hạn mức",
        "has_collateral": True,
    },
    "DHC": {
        "application_id": "a0000002-0002-4002-8002-000000000002",
        "company": {
            "company_name": "Công ty Cổ phần Đông Hải Bến Tre (Dohaco)",
            "tax_code": "1300358260",
            "cif_code": "CIF-DHC-002",
            "charter_capital": "804930480000.00",
            "company_type": "CP",
            "legal_representative": "Lê Bá Phương",
            "business_address": "Lô AIII, Khu công nghiệp Giao Long, Xã An Phước, Huyện Châu Thành, Tỉnh Bến Tre",
            "industry": "Sản xuất giấy Kraft công nghiệp và bao bì carton",
            "established_date": "2003-02-25",
        },
        "requested_amount": "220000000000.00",
        "currency": "VND",
        "loan_term_months": 36,
        "loan_purpose": "Tài trợ mở rộng dây chuyền sản xuất giấy Kraft và bổ sung vốn cho Công ty TNHH Giấy Giao Long",
        "facility_type": "vay món",
        "has_collateral": True,
    },
    "HAX": {
        "application_id": "a0000003-0003-4003-8003-000000000003",
        "company": {
            "company_name": "Công ty Cổ phần Dịch vụ Ô tô Hàng Xanh (Haxaco)",
            "tax_code": "0302000126",
            "cif_code": "CIF-HAX-003",
            "charter_capital": "1074372810000.00",
            "company_type": "CP",
            "legal_representative": "Đỗ Tiến Dũng",
            "business_address": "333 Điện Biên Phủ, Phường 15, Quận Bình Thạnh, TP. Hồ Chí Minh",
            "industry": "Phân phối và dịch vụ bảo dưỡng xe ô tô (Mercedes-Benz, MG)",
            "established_date": "2000-05-17",
        },
        "requested_amount": "180000000000.00",
        "currency": "VND",
        "loan_term_months": 12,
        "loan_purpose": "Cấp hạn mức tín dụng ngắn hạn phục vụ nhập lô xe thương mại và kinh doanh đại lý năm 2025-2026",
        "facility_type": "hạn mức",
        "has_collateral": True,
    },
    "TNG": {
        "application_id": "a0000004-0004-4004-8004-000000000004",
        "company": {
            "company_name": "Công ty Cổ phần Đầu tư và Thương mại TNG",
            "tax_code": "4600305723",
            "cif_code": "CIF-TNG-004",
            "charter_capital": "1226012350000.00",
            "company_type": "CP",
            "legal_representative": "Nguyễn Văn Thời",
            "business_address": "434/1 Đường Bắc Kạn, Phường Hoàng Văn Thụ, TP. Thái Nguyên, Tỉnh Thái Nguyên",
            "industry": "Sản xuất hàng may mặc xuất khẩu",
            "established_date": "1979-11-22",
        },
        "requested_amount": "120000000000.00",
        "currency": "VND",
        "loan_term_months": 24,
        "loan_purpose": "Bổ sung vốn lưu động nhập nguyên phụ liệu may mặc và đầu tư thiết bị tự động hóa nhà máy",
        "facility_type": "hạn mức",
        "has_collateral": True,
    },
}


def build_company_and_loan_meta(folder_code: str) -> dict[str, Any]:
    """Trả về thông số công ty & khoản vay (tự động generate nếu là thư mục công ty mới ngoài PRESET_COMPANIES)."""
    code = folder_code.strip().upper()
    if code in PRESET_COMPANIES:
        return dict(PRESET_COMPANIES[code])

    digest = hashlib.sha256(code.encode("utf-8")).hexdigest()
    numeric_suffix = str(int(digest[:8], 16) % 90000000 + 10000000)
    tax_code = f"01{numeric_suffix}"
    app_id = str(uuid.uuid5(SEED_NAMESPACE, f"los-application:{code}"))

    return {
        "application_id": app_id,
        "company": {
            "company_name": f"Công ty Cổ phần {code}",
            "tax_code": tax_code,
            "cif_code": f"CIF-{code}-{numeric_suffix[:4]}",
            "charter_capital": str(Decimal("500000000000.00")),
            "company_type": "CP",
            "legal_representative": f"Đại diện Pháp luật {code}",
            "business_address": "Khu Công nghiệp Trung tâm, Việt Nam",
            "industry": "Sản xuất và Thương mại tổng hợp",
            "established_date": date(2015, 1, 1).isoformat(),
        },
        "requested_amount": str(Decimal("100000000000.00")),
        "currency": "VND",
        "loan_term_months": 12,
        "loan_purpose": f"Bổ sung vốn lưu động phục vụ hoạt động sản xuất kinh doanh của {code}",
        "facility_type": "hạn mức",
        "has_collateral": True,
    }


def _sanitize_r2_key_segment(segment: str) -> str:
    cleaned = segment.replace("\ufffd", "").replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", cleaned).encode("ascii", "ignore").decode("ascii")
    normalized = re.sub(r"\s+", "_", normalized.strip())
    normalized = re.sub(r"[^A-Za-z0-9._-]", "", normalized)
    return normalized or "document.pdf"


def build_r2_object_key(data_dir: Path, file_path: Path) -> str:
    rel_parts = file_path.relative_to(data_dir).parts
    return "/".join(_sanitize_r2_key_segment(p) for p in rel_parts)


def infer_document_meta(company_code: str, rel_path: Path) -> tuple[str, str]:
    parts = [p.lower() for p in rel_path.parts]
    path_str = "/".join(parts)
    stem = rel_path.stem.replace("\ufffd", "")

    if "00_registry" in path_str or "dang_ky" in path_str or "dangky" in path_str or "gpkd" in path_str:
        doc_type = "giấy phép ĐKKD"
        doc_title = f"Giấy chứng nhận đăng ký doanh nghiệp - {company_code} ({stem})"
    elif "01_financial_statements" in path_str or "bctc" in path_str or "financial_statements" in path_str:
        doc_type = "báo cáo tài chính"
        fy = "2025" if "2025" in path_str else ("2024" if "2024" in path_str else "")
        doc_title = f"Báo cáo tài chính hợp nhất kiểm toán {fy} - {company_code}".strip()
    elif "02_annual_reports" in path_str or "annual_report" in path_str or "baocaothuongnien" in path_str:
        doc_type = "báo cáo thường niên"
        fy = "2025" if "2025" in path_str else ("2024" if "2024" in path_str else "")
        doc_title = f"Báo cáo thường niên {fy} - {company_code}".strip()
    elif "03_ownership_subsidiary" in path_str or "nghi-quyet" in path_str:
        doc_type = "nghị quyết HĐQT"
        doc_title = f"Nghị quyết HĐQT - {company_code} ({stem})"
    elif "03_corporate_actions" in path_str or "corporate_action" in path_str:
        if "quan" in stem.lower() or "vi-" in stem.lower():
            doc_type = "báo cáo quản trị"
            doc_title = f"Báo cáo tình hình quản trị công ty - {company_code}"
        else:
            doc_type = "nghị quyết HĐQT"
            doc_title = f"Tài liệu sự kiện doanh nghiệp / Nghị quyết - {company_code} ({stem})"
    else:
        doc_type = "hồ sơ khác"
        doc_title = f"{company_code} - {stem}"

    return doc_title[:500], doc_type


def _assert_r2_configured() -> None:
    s = get_settings()
    endpoint = (s.dms_r2_endpoint or "").strip()
    if not endpoint or "<ACCOUNT_ID>" in endpoint or not s.dms_r2_access_key_id or not s.dms_r2_secret_access_key:
        raise RuntimeError(
            "Chưa cấu hình đầy đủ DMS_R2_ENDPOINT, DMS_R2_ACCESS_KEY_ID, DMS_R2_SECRET_ACCESS_KEY trong backend/.env.\n"
            "  -> Vui lòng kiểm tra lại file backend/.env trước khi chạy publish_r2.py."
        )


def _update_manifest_file(new_entries: list[dict[str, Any]], *, partial_update: bool) -> None:
    """Ghi danh sách hồ sơ vay + tài liệu R2 ra `seed/los/applications.json`."""
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    if partial_update and MANIFEST_PATH.exists():
        existing: list[dict[str, Any]] = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        by_tax = {item["company"]["tax_code"]: item for item in existing}
        for entry in new_entries:
            by_tax[entry["company"]["tax_code"]] = entry
        final_list = list(by_tax.values())
    else:
        final_list = new_entries

    MANIFEST_PATH.write_text(
        json.dumps(final_list, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"✓ Đã cập nhật file manifest: {MANIFEST_PATH} ({len(final_list)} hồ sơ vay)")


async def publish_data_to_r2(
    data_dir: Path,
    *,
    companies: list[str] | None = None,
    overwrite: bool = False,
) -> list[dict[str, Any]]:
    if not data_dir.exists():
        raise FileNotFoundError(f"Không tìm thấy thư mục DATA: {data_dir}")

    _assert_r2_configured()
    dms_client = R2DmsClient()
    filter_set = {c.strip().upper() for c in companies} if companies else None

    company_dirs = sorted([d for d in data_dir.iterdir() if d.is_dir()])
    entries: list[dict[str, Any]] = []

    for comp_dir in company_dirs:
        code = comp_dir.name.upper()
        if filter_set and code not in filter_set:
            continue

        entry = build_company_and_loan_meta(code)
        files = sorted([f for f in comp_dir.rglob("*") if f.is_file() and not f.name.startswith(".")])

        docs: list[dict[str, str]] = []
        for fpath in files:
            r2_key = build_r2_object_key(data_dir, fpath)
            rel_inside_company = fpath.relative_to(comp_dir)
            doc_title, doc_type = infer_document_meta(code, rel_inside_company)
            mime_type = mimetypes.guess_type(fpath.name)[0] or "application/pdf"

            uri, uploaded = await dms_client.upload_bytes(
                r2_key,
                fpath.read_bytes(),
                content_type=mime_type,
                overwrite=overwrite,
            )
            status_label = "ĐÃ UPLOAD" if uploaded else "ĐÃ TỒN TẠI (bỏ qua)"
            print(f"  [R2] {status_label}: {uri}")
            docs.append(
                {
                    "doc_title": doc_title,
                    "document_type": doc_type,
                    "source_url": uri,
                }
            )

        entry["documents"] = docs
        entries.append(entry)

    _update_manifest_file(entries, partial_update=bool(filter_set))
    return entries


async def main(args: argparse.Namespace) -> None:
    try:
        data_dir = Path(args.data_dir).resolve()
        await publish_data_to_r2(
            data_dir,
            companies=args.company,
            overwrite=args.overwrite_r2,
        )
        if not args.no_db:
            await seed_base()
            await seed_applications_from_manifest()
    finally:
        await dispose_engine()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description="Maintainer Tool: Đẩy file từ DATA/ lên Cloudflare R2, xuất seed/los/applications.json và nạp DB"
    )
    ap.add_argument(
        "--data-dir",
        default=str(REPO_ROOT / "DATA"),
        help="Đường dẫn thư mục DATA (mặc định: ./DATA)",
    )
    ap.add_argument(
        "--company",
        nargs="+",
        help="Chỉ đẩy R2 và cập nhật manifest cho các mã công ty chỉ định (VD: --company ANV FPT)",
    )
    ap.add_argument(
        "--overwrite-r2",
        action="store_true",
        help="Ghi đè lại file trên R2 kể cả khi object key đã tồn tại",
    )
    ap.add_argument(
        "--no-db",
        action="store_true",
        help="Chỉ đẩy lên R2 và xuất seed/los/applications.json, không ghi vào PostgreSQL local",
    )
    asyncio.run(main(ap.parse_args()))
