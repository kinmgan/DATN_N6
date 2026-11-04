from __future__ import annotations

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import ApplicationStatus, WorkspaceStatus
from app.core.exceptions import BadRequestError, NotFoundError
from app.infrastructure.external import get_external_gateway
from app.modules.credit.dtos.credit import (
    CompanyOut,
    CreditApplicationDetailOut,
    CreditApplicationListItemOut,
    CreditApplicationListResponse,
)
from app.modules.credit.models import Company, CreditApplication
from app.modules.credit.repositories.credit_repository import CompanyRepository, CreditApplicationRepository
from app.modules.identity.models import User
from app.modules.workspace.models import SourceDocument, Workspace
from app.modules.workspace.services.workspace_service import WorkspaceService

logger = logging.getLogger(__name__)


class CreditService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.companies = CompanyRepository(session)
        self.applications = CreditApplicationRepository(session)
        self.workspace_service = WorkspaceService(session)

    async def get_all_credit_application(
        self,
        *,
        search: str | None = None,
        status: ApplicationStatus | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> CreditApplicationListResponse:
        """Khớp Step 3: getAllCreditApplication() -> gọi Step 4: findAllCreditApplication()."""
        rows, total = await self.applications.find_all_credit_application(
            search=search,
            status=status,
            offset=offset,
            limit=limit,
        )

        items = [
            CreditApplicationListItemOut(
                application_id=app.application_id,
                display_id=str(app.application_id),
                company_id=comp.company_id,
                company_name=comp.company_name,
                tax_code=comp.tax_code,
                requested_amount=app.requested_amount,
                currency=app.currency,
                loan_term_months=app.loan_term_months,
                facility_type=app.facility_type,
                loan_purpose=app.loan_purpose,
                has_collateral=app.has_collateral,
                status=app.status,
                onboard_at=app.onboard_at,
                workspace_id=ws.workspace_id if ws else None,
                workspace_status=ws.status if ws else None,
                assigned_analyst_id=analyst.user_id if analyst else None,
                assigned_analyst_name=analyst.username if analyst else None,
            )
            for app, comp, ws, analyst in rows
        ]

        return CreditApplicationListResponse(
            items=items,
            total=total,
            offset=offset,
            limit=limit,
        )

    # Giữ alias cho tương thích
    list_applications = get_all_credit_application

    async def get_application_details(self, application_id: uuid.UUID) -> CreditApplicationDetailOut:
        """Khớp Step 11: getApplicationDetails(applicationId) -> gọi Step 12: findById(applicationId)."""
        result = await self.applications.find_by_id(application_id)
        if not result:
            raise NotFoundError("Hồ sơ vay không tồn tại", details={"application_id": str(application_id)})

        app, comp, ws, analyst, doc_count = result
        return CreditApplicationDetailOut(
            application_id=app.application_id,
            display_id=str(app.application_id),
            company_id=comp.company_id,
            company_name=comp.company_name,
            tax_code=comp.tax_code,
            requested_amount=app.requested_amount,
            currency=app.currency,
            loan_term_months=app.loan_term_months,
            facility_type=app.facility_type,
            loan_purpose=app.loan_purpose,
            has_collateral=app.has_collateral,
            status=app.status,
            onboard_at=app.onboard_at,
            workspace_id=ws.workspace_id if ws else None,
            workspace_status=ws.status if ws else None,
            assigned_analyst_id=analyst.user_id if analyst else None,
            assigned_analyst_name=analyst.username if analyst else None,
            company=CompanyOut.model_validate(comp),
            source_document_count=doc_count,
        )

    # Giữ alias cho tương thích
    get_application = get_application_details

    async def process_application(
        self,
        application_id: uuid.UUID,
        admin_user: User,
        analyst_id: uuid.UUID | None = None,
    ) -> tuple[Workspace, ApplicationStatus, CreditApplication]:
        """Khớp Step 19: processApplication(application_id) -> gọi Step 20: WorkspaceService."""
        app = await self.applications.get(application_id)
        if not app:
            raise NotFoundError("Hồ sơ vay không tồn tại")

        if app.status == ApplicationStatus.CLOSED:
            raise BadRequestError("Hồ sơ đã đóng, không thể xử lý lại")

        comp = await self.companies.get(app.company_id)
        if not comp:
            raise NotFoundError("Doanh nghiệp liên kết không tồn tại")

        # Step 20: call WorkspaceService -> tạo Workspace (CREATED), gán status IN_PROCESSING, lưu workspace
        saved_workspace, app_status = await self.workspace_service.create_workspace_for_application(
            application=app,
            title=f"Thẩm định {comp.company_name}",
            admin_id=admin_user.user_id,
            analyst_id=analyst_id,
        )

        # Step 26 -> 27: Trả về (savedWorkspace, applicationStatus, application)
        return saved_workspace, app_status, app

    async def close_application(
        self,
        application_id: uuid.UUID,
        admin_user: User,
        reason: str | None = None,
    ) -> CreditApplicationDetailOut:
        """Đóng hồ sơ vay: chuyển trạng thái sang CLOSED và đóng workspace liên kết."""
        app = await self.applications.get(application_id)
        if not app:
            raise NotFoundError("Hồ sơ vay không tồn tại")

        app.status = ApplicationStatus.CLOSED

        ws = await self.workspace_service.workspaces.get_by_application(application_id)
        if ws:
            ws.status = WorkspaceStatus.CLOSED

        await self.session.commit()
        return await self.get_application_details(application_id)

    async def sync_los_applications(self) -> int:
        """Đồng bộ danh sách hồ sơ vay từ LOS Mock/Gateway vào CSDL."""
        gateway = get_external_gateway()
        apps = await gateway.los.list_applications()
        synced_count = 0

        for a in apps:
            comp_dump = a.company.model_dump()
            company = await self.session.scalar(
                select(Company).where(Company.tax_code == a.company.tax_code)
            )
            if not company:
                company = Company(**comp_dump)
                self.session.add(company)
                await self.session.flush()
            else:
                for k, v in comp_dump.items():
                    setattr(company, k, v)
                await self.session.flush()

            credit_app = await self.session.get(CreditApplication, a.application_id)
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
                self.session.add(credit_app)
                await self.session.flush()
                synced_count += 1
            else:
                credit_app.requested_amount = a.requested_amount
                credit_app.currency = a.currency
                credit_app.loan_term_months = a.loan_term_months
                credit_app.loan_purpose = a.loan_purpose
                credit_app.facility_type = a.facility_type
                credit_app.has_collateral = a.has_collateral
                await self.session.flush()

            for doc in a.documents:
                existing_doc = await self.session.scalar(
                    select(SourceDocument).where(
                        SourceDocument.application_id == credit_app.application_id,
                        SourceDocument.source_url == doc.source_url,
                    )
                )
                if not existing_doc:
                    self.session.add(
                        SourceDocument(
                            application_id=credit_app.application_id,
                            workspace_id=None,
                            content_id=None,
                            doc_title=doc.doc_title,
                            document_type=doc.document_type,
                            source_url=doc.source_url,
                        )
                    )

        await self.session.commit()
        return synced_count
