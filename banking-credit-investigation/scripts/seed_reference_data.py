"""Nạp dữ liệu tham chiếu tối thiểu: external_source_systems (CIC, T24, DMS, LOS). Idempotent.

Chạy: cd backend && python ../scripts/seed_reference_data.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import create_engine, text  # noqa: E402

from app.core.config import settings  # noqa: E402

SYSTEMS = [
    ("CIC", "Trung tâm Thông tin Tín dụng Quốc gia", "Lịch sử nợ, nhóm nợ"),
    ("T24", "Core Banking T24", "Số dư, hạn mức, sao kê"),
    ("DMS", "Document Management System", "File hồ sơ vay"),
    ("LOS", "Loan Origination System", "Hồ sơ vay mới"),
]


def main() -> None:
    engine = create_engine(settings.database_url_sync)
    with engine.begin() as conn:
        for code, name, desc in SYSTEMS:
            conn.execute(
                text(
                    "INSERT INTO external_source_systems (system_code, system_name, description) "
                    "VALUES (:code, :name, :desc) ON CONFLICT (system_code) DO NOTHING"
                ),
                {"code": code, "name": name, "desc": desc},
            )
    print(f"Seeded {len(SYSTEMS)} external source systems.")


if __name__ == "__main__":
    main()
