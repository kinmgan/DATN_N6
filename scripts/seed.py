"""Nạp dữ liệu nền & hồ sơ vay từ manifest `seed/los/applications.json` vào PostgreSQL.

Script này dành cho MỌI THÀNH VIÊN trong nhóm (và môi trường Docker):
  - KHÔNG cần thư mục `DATA/` trên máy.
  - KHÔNG gọi API upload lên Cloudflare R2.
  - Chỉ đọc `seed/los/applications.json` (đã commit trên Git) và INSERT/UPSERT vào PostgreSQL:
      1. `external_source_systems` (DMS, T24, CIC, LOS) + `users` (admin, analyst)
      2. `companies`
      3. `credit_applications`
      4. `source_documents` (với `source_url = r2://<bucket>/<key>` đã được Maintainer đẩy lên R2 trước đó)

Cách chạy:
  - `make seed` (hoặc `.\.venv\Scripts\python.exe scripts\seed.py`)
  - `make seed-demo` (hoặc `.\.venv\Scripts\python.exe scripts\seed.py --demo`): tạo thêm sẵn Workspace + phân công cho analyst.

Lưu ý cho Maintainer (người giữ thư mục `DATA/` và R2 Write Key):
  - Khi muốn đẩy file từ `DATA/` lên R2 và cập nhật `seed/los/applications.json`, hãy dùng:
      `make publish-r2` (hoặc `.\.venv\Scripts\python.exe scripts\publish_r2.py`)
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from sqlalchemy import select  # noqa: E402

from app.core.enums import (  # noqa: E402
    ApplicationStatus,
    AssignmentStatus,
    SourceSystemStatus,
    UserRole,
    WorkspaceStatus,
)
from app.core.security import hash_password  # noqa: E402
from app.infrastructure.database import dispose_engine, session_scope  # noqa: E402
from app.infrastructure.external.mock_data import load_seed  # noqa: E402
from app.infrastructure.external.schemas import LosApplication  # noqa: E402
from app.modules import registry  # noqa: E402, F401
from app.modules.credit.models import Company, CreditApplication  # noqa: E402
from app.modules.external_query.models import ExternalSourceSystem  # noqa: E402
from app.modules.identity.models import User  # noqa: E402
from app.modules.workspace.models import SourceDocument, Workspace, WorkspaceAssignment  # noqa: E402


async def seed_appraisal_template() -> None:
    from app.modules.appraisal.services.template_service import AppraisalTemplateService

    changes: list[str] = []
    async with session_scope() as session:
        svc = AppraisalTemplateService(session)
        tpl, created = await svc.seed_default_template()
        if not created:
            changes.extend(await svc.apply_screening_defaults())
            changes.extend(await svc.apply_cross_check_defaults())
            changes.extend(await svc.apply_judgement_defaults())
    print(f"{'✓ Đã tạo' if created else '• Đã có'} template thẩm định mặc định: {tpl.name}")
    for change in changes:
        print(f"  + {change}")


SYSTEMS = [
    ("DMS", "Hệ thống quản lý tài liệu (DMS)", "Kho tài liệu hồ sơ vay (Cloudflare R2)"),
    ("T24", "Core Banking T24", "Số dư, giao dịch tài khoản"),
    ("CIC", "Trung tâm Thông tin Tín dụng (CIC)", "Lịch sử tín dụng, nhóm nợ"),
    ("LOS", "Hệ thống khởi tạo khoản vay (LOS)", "Tiếp nhận hồ sơ đề nghị cấp tín dụng"),
]
USERS = [
    ("admin", "admin@local.dev", "admin123", UserRole.ADMIN),
    ("analyst", "analyst@local.dev", "analyst123", UserRole.ANALYST),
]


async def seed_base() -> None:
    """Nạp 4 hệ thống nguồn ngoài và tài khoản admin/analyst dev (idempotent)."""
    async with session_scope() as s:
        for code, name, desc in SYSTEMS:
            if not await s.scalar(select(ExternalSourceSystem).where(ExternalSourceSystem.system_code == code)):
                s.add(
                    ExternalSourceSystem(
                        system_code=code,
                        system_name=name,
                        description=desc,
                        status=SourceSystemStatus.HEALTHY,
                    )
                )
        for username, email, pw, role in USERS:
            if not await s.scalar(select(User).where(User.username == username)):
                s.add(User(username=username, email=email, password_hash=hash_password(pw), role=role))
    print("✓ Đã nạp 4 hệ thống nguồn ngoài (DMS, T24, CIC, LOS) + tài khoản dev (admin, analyst)")


async def seed_applications_from_manifest(*, create_workspace: bool = False) -> None:
    """Đọc `seed/los/applications.json` và INSERT/UPSERT vào `companies`, `credit_applications`, `source_documents`."""
    raw_items = load_seed("los/applications.json")
    if not raw_items:
        print("⚠ Không có dữ liệu trong seed/los/applications.json")
        return

    async with session_scope() as s:
        admin = await s.scalar(select(User).where(User.username == "admin")) if create_workspace else None
        analyst = await s.scalar(select(User).where(User.username == "analyst")) if create_workspace else None

        new_companies = 0
        new_apps = 0
        new_docs = 0

        for raw in raw_items:
            a = LosApplication.model_validate(raw)
            comp_dump = a.company.model_dump()

            # 1. Upsert Company theo tax_code
            company = await s.scalar(select(Company).where(Company.tax_code == a.company.tax_code))
            if not company:
                company = Company(**comp_dump)
                s.add(company)
                await s.flush()
                new_companies += 1
            else:
                for k, v in comp_dump.items():
                    setattr(company, k, v)
                await s.flush()

            # 2. Upsert CreditApplication theo application_id
            credit_app = await s.get(CreditApplication, a.application_id)
            if not credit_app:
                credit_app = CreditApplication(
                    application_id=a.application_id,
                    company_id=company.company_id,
                    requested_amount=a.requested_amount,
                    currency=a.currency,
                    loan_term_months=a.loan_term_months,
                    loan_purpose=a.loan_purpose,
                    status=ApplicationStatus.ONBOARDED,
                    facility_type=a.facility_type,
                    has_collateral=a.has_collateral,
                )
                s.add(credit_app)
                await s.flush()
                new_apps += 1
            else:
                credit_app.company_id = company.company_id
                credit_app.requested_amount = a.requested_amount
                credit_app.currency = a.currency
                credit_app.loan_term_months = a.loan_term_months
                credit_app.loan_purpose = a.loan_purpose
                credit_app.facility_type = a.facility_type
                credit_app.has_collateral = a.has_collateral
                await s.flush()

            # 3. Nếu chạy kèm --demo thì tạo luôn Workspace + phân công cho analyst
            ws_id = None
            if create_workspace and admin and analyst:
                ws = await s.scalar(
                    select(Workspace).where(Workspace.credit_application_id == credit_app.application_id)
                )
                if not ws:
                    ws = Workspace(
                        credit_application_id=credit_app.application_id,
                        title=f"Thẩm định {company.company_name}",
                        status=WorkspaceStatus.READY,
                    )
                    s.add(ws)
                    await s.flush()
                    s.add(
                        WorkspaceAssignment(
                            workspace_id=ws.workspace_id,
                            admin_id=admin.user_id,
                            analyst_id=analyst.user_id,
                            status=AssignmentStatus.ASSIGNED,
                        )
                    )
                ws_id = ws.workspace_id

            # 4. Upsert SourceDocument theo (application_id, source_url)
            for doc in a.documents:
                existing_doc = await s.scalar(
                    select(SourceDocument).where(
                        SourceDocument.application_id == credit_app.application_id,
                        SourceDocument.source_url == doc.source_url,
                    )
                )
                if not existing_doc:
                    s.add(
                        SourceDocument(
                            application_id=credit_app.application_id,
                            workspace_id=ws_id,
                            content_id=None,
                            doc_title=doc.doc_title,
                            document_type=doc.document_type,
                            source_url=doc.source_url,
                        )
                    )
                    new_docs += 1
                else:
                    existing_doc.doc_title = doc.doc_title
                    existing_doc.document_type = doc.document_type
                    if ws_id and existing_doc.workspace_id is None:
                        existing_doc.workspace_id = ws_id

    print(
        f"✓ Đã seed từ seed/los/applications.json vào CSDL: "
        f"+{new_companies} công ty mới, +{new_apps} hồ sơ vay mới, +{new_docs} tài liệu nguồn (source_documents) mới."
    )


async def main(demo: bool) -> None:
    try:
        await seed_base()
        await seed_applications_from_manifest(create_workspace=demo)
        await seed_appraisal_template()
    finally:
        await dispose_engine()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Nạp dữ liệu mẫu từ seed/los/applications.json vào PostgreSQL")
    ap.add_argument(
        "--demo",
        action="store_true",
        help="Tạo kèm sẵn Workspace (READY) và phân công cho tài khoản analyst",
    )
    asyncio.run(main(ap.parse_args().demo))
