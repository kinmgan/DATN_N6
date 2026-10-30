from __future__ import annotations

from sqlalchemy import select

from app.infrastructure.base_repository import BaseRepository
from app.modules.credit.models import Company, CreditApplication


class CompanyRepository(BaseRepository[Company]):
    model = Company

    async def get_by_tax_code(self, tax_code: str) -> Company | None:
        return await self.session.scalar(select(Company).where(Company.tax_code == tax_code))

    async def get_by_cif(self, cif_code: str) -> Company | None:
        return await self.session.scalar(select(Company).where(Company.cif_code == cif_code))


class CreditApplicationRepository(BaseRepository[CreditApplication]):
    model = CreditApplication
