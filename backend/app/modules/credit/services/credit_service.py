from __future__ import annotations

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import ApplicationStatus, DocumentProcessingStatus, WorkspaceStatus
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.infrastructure.external import get_external_gateway
from app.infrastructure.redis import get_document_errors, get_workspace_sync_state
from app.modules.credit.dtos.credit import (
    ApplicationDocumentOut,
    AssignmentResultOut,
    CompanyOut,
    CreditApplicationDetailOut,
    CreditApplicationListItemOut,
    CreditApplicationListResponse,
    RetryApplicationResultOut,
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

    async def _build_app_document_stats(
        self,
        doc_rows: list[tuple[SourceDocument, object | None]],
        workspace_id: uuid.UUID | None,
    ) -> tuple[int, int, int, int, str | None, str | None, list[ApplicationDocumentOut]]:
        lookup_ids: list[uuid.UUID] = []
        for sdoc, _dcontent in doc_rows:
            lookup_ids.append(sdoc.doc_id)
            if sdoc.content_id:
                lookup_ids.append(sdoc.content_id)
        err_map = await get_document_errors(lookup_ids)
        ws_state = await get_workspace_sync_state(workspace_id) if workspace_id else None

        out_docs: list[ApplicationDocumentOut] = []
        indexed = 0
        failed = 0
        for sdoc, dcontent in doc_rows:
            cid_err = err_map.get(str(sdoc.content_id)) if sdoc.content_id else None
            doc_err = cid_err or err_map.get(str(sdoc.doc_id))
            raw_status = getattr(dcontent, "status", None)
            page_count = getattr(dcontent, "page_count", None)

            if raw_status == DocumentProcessingStatus.INDEXED:
                st = DocumentProcessingStatus.INDEXED
                indexed += 1
            elif raw_status == DocumentProcessingStatus.FAILED or (raw_status is None and doc_err):
                st = DocumentProcessingStatus.FAILED
                failed += 1
            elif raw_status == DocumentProcessingStatus.TEXT_EXTRACTED:
                st = DocumentProcessingStatus.TEXT_EXTRACTED
            else:
                st = DocumentProcessingStatus.PENDING

            out_docs.append(
                ApplicationDocumentOut(
                    doc_id=sdoc.doc_id,
                    content_id=sdoc.content_id,
                    doc_title=sdoc.doc_title,
                    document_type=sdoc.document_type,
                    source_url=sdoc.source_url,
                    status=st,
                    page_count=page_count,
                    error_message=doc_err if st != DocumentProcessingStatus.INDEXED else None,
                    synced_at=sdoc.synced_at,
                )
            )

        total = len(doc_rows)
        pending = max(0, total - indexed - failed)
        step = ws_state.get("step") if isinstance(ws_state, dict) else None
        ws_err = ws_state.get("error_message") if isinstance(ws_state, dict) else None
        if not ws_err and failed > 0:
            ws_err = f"Có {failed}/{total} tài liệu gặp lỗi trong quá trình xử lý."
        return total, indexed, failed, pending, step, ws_err, out_docs

    async def get_all_credit_application(
        self,
        *,
        search: str | None = None,
        status: ApplicationStatus | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> CreditApplicationListResponse:
        
        rows, total = await self.applications.find_all_credit_application(
            search=search,
            status=status,
            offset=offset,
            limit=limit,
        )
        docs_by_app = await self.applications.get_documents_by_applications(
            [app.application_id for app, _, _, _ in rows]
        )

        items: list[CreditApplicationListItemOut] = []
        for app, comp, ws, analyst in rows:
            doc_rows = docs_by_app.get(app.application_id, [])
            tot_d, idx_d, fail_d, pend_d, step, ws_err, _ = await self._build_app_document_stats(
                doc_rows, ws.workspace_id if ws else None
            )
            items.append(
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
                    total_documents=tot_d,
                    indexed_documents=idx_d,
                    failed_documents=fail_d,
                    pending_documents=pend_d,
                    processing_step=step,
                    processing_error=ws_err,
                )
            )

        return CreditApplicationListResponse(
            items=items,
            total=total,
            offset=offset,
            limit=limit,
        )

    # Giữ alias cho tương thích
    list_applications = get_all_credit_application

    async def get_application_details(self, application_id: uuid.UUID) -> CreditApplicationDetailOut:
        
        result = await self.applications.find_by_id(application_id)
        if not result:
            raise NotFoundError("Hồ sơ vay không tồn tại", details={"application_id": str(application_id)})

        app, comp, ws, analyst, doc_count = result
        docs_by_app = await self.applications.get_documents_by_applications([application_id])
        doc_rows = docs_by_app.get(application_id, [])
        tot_d, idx_d, fail_d, pend_d, step, ws_err, out_docs = await self._build_app_document_stats(
            doc_rows, ws.workspace_id if ws else None
        )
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
            total_documents=tot_d or doc_count,
            indexed_documents=idx_d,
            failed_documents=fail_d,
            pending_documents=pend_d,
            processing_step=step,
            processing_error=ws_err,
            company=CompanyOut.model_validate(comp),
            source_document_count=doc_count,
            documents=out_docs,
        )

    # Giữ alias cho tương thích
    get_application = get_application_details

    async def process_application(
        self,
        application_id: uuid.UUID,
        admin_user: User,
        analyst_id: uuid.UUID | None = None,
    ) -> tuple[Workspace, ApplicationStatus, CreditApplication]:
        # Khóa dòng hồ sơ: 2 Admin tiếp nhận đồng thời -> request đến sau chờ rồi thấy IN_PROCESSING -> 409.
        app = await self.session.get(
            CreditApplication, application_id, with_for_update=True, populate_existing=True
        )
        if not app:
            raise NotFoundError("Hồ sơ vay không tồn tại")

        if app.status == ApplicationStatus.CLOSED:
            raise BadRequestError("Hồ sơ đã đóng, không thể xử lý lại")
        if app.status == ApplicationStatus.IN_PROCESSING:
            raise ConflictError(
                "Hồ sơ đã được tiếp nhận. Dùng chức năng đổi phân công hoặc thử lại xử lý."
            )

        comp =await self.companies.get(app.company_id)
        if not comp:
            raise NotFoundError("Doanh nghiệp liên kết không tồn tại")

        saved_workspace, app_status = await self.workspace_service.create_workspace_for_application(
            application=app,
            title=f"Thẩm định {comp.company_name}",
            admin_id=admin_user.user_id,
            analyst_id=analyst_id,
        )
        return saved_workspace, app_status, app

    async def update_application_assignment(
        self,
        application_id: uuid.UUID,
        admin_user: User,
        analyst_id: uuid.UUID | None,
    ) -> AssignmentResultOut:
        """Gán, đổi hoặc gỡ chuyên viên thẩm định cho Workspace của hồ sơ vay."""
        app = await self.applications.get(application_id)
        if not app:
            raise NotFoundError("Hồ sơ vay không tồn tại")
        if app.status == ApplicationStatus.CLOSED:
            raise ConflictError("Hồ sơ đã đóng, không thể thay đổi phân công")

        ws = await self.workspace_service.workspaces.get_by_application(application_id)
        if not ws:
            raise BadRequestError("Hồ sơ chưa được khởi tạo Workspace. Vui lòng nhấn Xử lý hồ sơ trước.")

        ws, analyst = await self.workspace_service.assign_analyst(
            workspace_id=ws.workspace_id,
            admin_id=admin_user.user_id,
            analyst_id=analyst_id,
        )
        await self.session.commit()

        msg = (
            f"Đã phân công chuyên viên {analyst.username}"
            if analyst
            else "Đã gỡ chuyên viên phụ trách khỏi workspace"
        )
        return AssignmentResultOut(
            application_id=application_id,
            workspace_id=ws.workspace_id,
            workspace_status=ws.status,
            assigned_analyst_id=analyst.user_id if analyst else None,
            assigned_analyst_name=analyst.username if analyst else None,
            message=msg,
        )

    async def retry_application_processing(
        self,
        application_id: uuid.UUID,
        admin_user: User,
        doc_id: uuid.UUID | None = None,
    ) -> RetryApplicationResultOut:
        """Kích hoạt đồng bộ và bóc tách lại cho Workspace / tài liệu bị lỗi của hồ sơ."""
        app = await self.applications.get(application_id)
        if not app:
            raise NotFoundError("Hồ sơ vay không tồn tại")
        if app.status == ApplicationStatus.CLOSED:
            raise BadRequestError("Hồ sơ đã đóng, không thể xử lý lại")

        ws = await self.workspace_service.workspaces.get_by_application(application_id)
        if not ws:
            raise BadRequestError("Hồ sơ chưa được khởi tạo Workspace. Vui lòng nhấn Xử lý hồ sơ trước.")

        message = await self.workspace_service.retry_workspace_processing(
            workspace=ws,
            admin_id=admin_user.user_id,
            doc_id=doc_id,
        )
        await self.session.commit()
        return RetryApplicationResultOut(
            application_id=application_id,
            workspace_id=ws.workspace_id,
            workspace_status=ws.status,
            message=message,
        )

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
        if app.status == ApplicationStatus.CLOSED:
            raise ConflictError("Hồ sơ đã đóng trước đó")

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
