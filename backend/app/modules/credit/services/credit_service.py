from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.credit.repositories.credit_repository import CompanyRepository, CreditApplicationRepository


class CreditService:
    def __init__(self, session: AsyncSession):
        self.companies = CompanyRepository(session)
        self.applications = CreditApplicationRepository(session)

    # TODO(ban): UC-01 nhận hồ sơ từ LOS: upsert company (theo tax_code) + credit_application
    # (giữ nguyên application_id của LOS), rồi tạo workspace qua WorkspaceService.
    # Dữ liệu đầu vào: app.infrastructure.external.schemas.LosApplication
