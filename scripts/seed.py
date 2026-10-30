"""Nạp dữ liệu nền. Chạy:  make seed   (hoặc  python ../scripts/seed.py [--demo] từ thư mục backend)

Mặc định (idempotent, an toàn chạy nhiều lần):
  - 4 hệ thống nguồn ngoài: DMS, T24, CIC, LOS
  - tài khoản dev: admin / admin123 (ADMIN), analyst / analyst123 (ANALYST)   <-- ĐỔI/XOÁ ở môi trường thật
Với --demo: thêm hồ sơ mẫu từ seed/los (công ty, hồ sơ, workspace READY, phân công analyst).
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import select  # noqa: E402

from app.core.enums import AssignmentStatus, SourceSystemStatus, UserRole, WorkspaceStatus  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.infrastructure.database import dispose_engine, session_scope  # noqa: E402
from app.infrastructure.external.mock_data import load_seed  # noqa: E402
from app.modules.credit.models import Company, CreditApplication  # noqa: E402
from app.modules.external_query.models import ExternalSourceSystem  # noqa: E402
from app.modules.identity.models import User  # noqa: E402
from app.modules.workspace.models import Workspace, WorkspaceAssignment  # noqa: E402

SYSTEMS = [
    ("DMS", "Hệ thống quản lý tài liệu (DMS)", "Kho tài liệu hồ sơ vay"),
    ("T24", "Core Banking T24", "Số dư, giao dịch tài khoản"),
    ("CIC", "Trung tâm Thông tin Tín dụng (CIC)", "Lịch sử tín dụng, nhóm nợ"),
    ("LOS", "Hệ thống khởi tạo khoản vay (LOS)", "Tiếp nhận hồ sơ đề nghị cấp tín dụng"),
]
USERS = [
    ("admin", "admin@local.dev", "admin123", UserRole.ADMIN),
    ("analyst", "analyst@local.dev", "analyst123", UserRole.ANALYST),
]


async def seed_base() -> None:
    async with session_scope() as s:
        for code, name, desc in SYSTEMS:
            if not await s.scalar(select(ExternalSourceSystem).where(ExternalSourceSystem.system_code == code)):
                s.add(ExternalSourceSystem(system_code=code, system_name=name, description=desc,
                                           status=SourceSystemStatus.HEALTHY))
        for username, email, pw, role in USERS:
            if not await s.scalar(select(User).where(User.username == username)):
                s.add(User(username=username, email=email, password_hash=hash_password(pw), role=role))
    print("✓ nguồn ngoài + tài khoản dev")


async def seed_demo() -> None:
    from app.infrastructure.external.schemas import LosApplication

    async with session_scope() as s:
        admin = await s.scalar(select(User).where(User.username == "admin"))
        analyst = await s.scalar(select(User).where(User.username == "analyst"))
        for raw in load_seed("los/applications.json"):
            a = LosApplication.model_validate(raw)
            company = await s.scalar(select(Company).where(Company.tax_code == a.company.tax_code))
            if not company:
                company = Company(**a.company.model_dump())
                s.add(company)
                await s.flush()
            if await s.get(CreditApplication, a.application_id):
                continue
            s.add(CreditApplication(
                application_id=a.application_id, company_id=company.company_id,
                requested_amount=a.requested_amount, currency=a.currency, loan_term_months=a.loan_term_months,
                loan_purpose=a.loan_purpose, facility_type=a.facility_type, has_collateral=a.has_collateral))
            await s.flush()
            ws = Workspace(credit_application_id=a.application_id, title=f"Thẩm định {company.company_name}",
                           status=WorkspaceStatus.READY)
            s.add(ws)
            await s.flush()
            s.add(WorkspaceAssignment(workspace_id=ws.workspace_id, admin_id=admin.user_id,
                                      analyst_id=analyst.user_id, status=AssignmentStatus.ASSIGNED))
    print("✓ hồ sơ mẫu + workspace + phân công")


async def main(demo: bool) -> None:
    await seed_base()
    if demo:
        await seed_demo()
    await dispose_engine()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="nạp thêm hồ sơ/workspace mẫu")
    asyncio.run(main(ap.parse_args().demo))
