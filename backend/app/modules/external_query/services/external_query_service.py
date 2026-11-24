from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING, Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestError,
    CircuitOpenError,
    ExternalSourceError,
    ForbiddenError,
    NotFoundError,
)
from app.infrastructure.external import ExternalGateway, get_external_gateway
from app.modules.credit.models import Company, CreditApplication
from app.modules.external_query.dtos.external_query import (
    DirectCicQueryOut,
    DirectT24QueryOut,
    ExternalQueryRecordDetailOut,
    WorkspaceExternalContextOut,
)
from app.modules.external_query.models import ExternalQueryRecord, ExternalSourceSystem
from app.modules.external_query.repositories.external_query_repository import (
    ExternalQueryRecordRepository,
    ExternalSourceSystemRepository,
)
from app.modules.workspace.models import Workspace

if TYPE_CHECKING:
    from app.modules.audit.dtos.audit import AuditLogFilter


def _to_decimal(val: Any) -> Decimal:
    """Chuyển đổi giá trị số sang `Decimal` an toàn."""
    if val is None:
        return Decimal("0")
    try:
        return Decimal(str(val))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0")


def _summarize_t24_accounts(accounts_list: list[dict[str, Any]]) -> dict[str, Any]:
    """Tổng hợp số dư CASA, tổng giao dịch CREDIT/DEBIT và doanh số 12 tháng cho báo cáo T24."""
    total_balance = Decimal("0")
    total_credit_tx = Decimal("0")
    total_debit_tx = Decimal("0")
    credit_turnover_12m = Decimal("0")
    has_turnover_12m = False
    tx_count = 0

    for acc in accounts_list:
        total_balance += _to_decimal(acc.get("balance"))
        if acc.get("credit_turnover_12m") is not None:
            has_turnover_12m = True
            credit_turnover_12m += _to_decimal(acc.get("credit_turnover_12m"))
        for tx in acc.get("transactions") or []:
            if not isinstance(tx, dict):
                continue
            tx_count += 1
            amt = _to_decimal(tx.get("amount"))
            direction = str(tx.get("direction") or "").strip().upper()
            if direction == "CREDIT":
                total_credit_tx += amt
            elif direction == "DEBIT":
                total_debit_tx += amt

    summary: dict[str, Any] = {
        "account_count": len(accounts_list),
        "total_balance": str(total_balance),
        "total_credit_transactions": str(total_credit_tx),
        "total_debit_transactions": str(total_debit_tx),
        "transaction_count": tx_count,
    }
    if has_turnover_12m:
        summary["credit_turnover_12m"] = str(credit_turnover_12m)
    return summary


class ExternalQueryService:
    def __init__(self, session: AsyncSession, gateway: ExternalGateway | None = None):
        self.session = session
        self.systems = ExternalSourceSystemRepository(session)
        self.records = ExternalQueryRecordRepository(session)
        self.gateway = gateway or get_external_gateway()

    async def record_query(
        self,
        *,
        workspace_id: uuid.UUID,
        system_code: str,
        lookup_key: str,
        user_id: uuid.UUID | None = None,
        run_id: uuid.UUID | None = None,
        response_result: Any = None,
        response_status: str = "SUCCESS",
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> ExternalQueryRecord:
        """Ghi 1 dòng nhật ký (append-only). MỌI lần gọi nguồn ngoài - kể cả lỗi/timeout - phải đi qua đây
        để trích dẫn (citation_references.external_query_record_id) và kiểm toán (UC-04) truy vết được.

        Đúng một trong user_id / run_id (ràng buộc CHECK ở DB).
        """
        if (user_id is None) == (run_id is None):
            raise BadRequestError("Cần đúng một trong user_id hoặc run_id")
        system = await self.systems.get_by_code(system_code)
        if system is None:
            raise NotFoundError(f"Chưa đăng ký hệ thống nguồn {system_code} (chạy `make seed`)")
        return await self.records.add(
            ExternalQueryRecord(
                workspace_id=workspace_id,
                external_source_system_id=system.external_source_system_id,
                user_id=user_id,
                run_id=run_id,
                lookup_key=lookup_key,
                response_result=response_result,
                response_status=response_status,
                start_date=start_date,
                end_date=end_date,
            )
        )

    async def list_records(self, **filters: Any) -> list[ExternalQueryRecord]:
        return await self.records.search(**filters)

    async def get_workspace_context(self, workspace_id: uuid.UUID) -> WorkspaceExternalContextOut:
        """Lấy thông tin định danh chuẩn của doanh nghiệp thuộc Workspace hiện tại từ hồ sơ LOS."""
        stmt = (
            select(Workspace, CreditApplication, Company)
            .join(
                CreditApplication,
                CreditApplication.application_id == Workspace.credit_application_id,
            )
            .join(Company, Company.company_id == CreditApplication.company_id)
            .where(Workspace.workspace_id == workspace_id)
        )
        row = (await self.session.execute(stmt)).first()
        if row is None:
            raise NotFoundError("Không tìm thấy thông tin doanh nghiệp và hồ sơ vay của Workspace hiện tại.")
        ws, app, company = row
        return WorkspaceExternalContextOut(
            workspace_id=ws.workspace_id,
            application_id=app.application_id,
            company_id=company.company_id,
            company_name=company.company_name,
            tax_code=company.tax_code,
            cif_code=company.cif_code,
            legal_representative=company.legal_representative,
            requested_amount=app.requested_amount,
            facility_type=app.facility_type,
        )

    async def query_cic_direct(
        self,
        *,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        requested_tax_code: str | None = None,
    ) -> DirectCicQueryOut:
        """UC-05a: Chuyên viên tra cứu trực tiếp báo cáo tín dụng CIC theo MST.
        - Nếu không truyền `requested_tax_code`, mặc định dùng `tax_code` của doanh nghiệp trong Workspace.
        - Nếu MST tra cứu khác `ctx.tax_code` hoặc `company_name` trong báo cáo CIC lệch so với hồ sơ,
          gắn cờ `identity_mismatch_warning = True` kèm `warning_message`.
        - Mọi lần gọi đều ghi `ExternalQueryRecord` bất biến với `user_id` (`run_id = None`).
        """
        ctx = await self.get_workspace_context(workspace_id)
        lookup_tax = (requested_tax_code or ctx.tax_code or "").strip()
        if not lookup_tax:
            raise BadRequestError("Vui lòng cung cấp Mã số thuế (tax_code) để tra cứu CIC.")

        try:
            report_obj = await self.gateway.cic.get_credit_report(lookup_tax)
        except ExternalSourceError as exc:
            err_status = (
                "TIMEOUT"
                if "timeout" in str(exc).lower() or isinstance(exc, CircuitOpenError)
                else "FAILED"
            )
            await self.record_query(
                workspace_id=workspace_id,
                system_code="CIC",
                lookup_key=lookup_tax,
                user_id=user_id,
                response_result={"error": str(exc), "tax_code": lookup_tax},
                response_status=err_status,
            )
            raise
        except Exception as exc:
            await self.record_query(
                workspace_id=workspace_id,
                system_code="CIC",
                lookup_key=lookup_tax,
                user_id=user_id,
                response_result={"error": str(exc), "tax_code": lookup_tax},
                response_status="FAILED",
            )
            raise ExternalSourceError("CIC", f"Không thể truy vấn hệ thống CIC: {exc}") from exc

        report_dict: dict[str, Any] | None = None
        if report_obj is not None:
            report_dict = (
                report_obj.model_dump(mode="json")
                if hasattr(report_obj, "model_dump")
                else dict(report_obj)
            )
            response_status = "SUCCESS"
        else:
            response_status = "NOT_FOUND"

        identity_mismatch_warning = False
        warning_message: str | None = None
        ws_tax = (ctx.tax_code or "").strip()
        report_company_name = (
            str(report_dict.get("company_name") or "").strip() if report_dict else ""
        )
        report_tax_code = (
            str(report_dict.get("tax_code") or "").strip() if report_dict else ""
        )

        if lookup_tax != ws_tax or (report_tax_code and report_tax_code != ws_tax):
            identity_mismatch_warning = True
            warning_message = (
                f"Cảnh báo chưa xác minh định danh: Mã số thuế tra cứu ({lookup_tax}) "
                f"không khớp với MST doanh nghiệp trong hồ sơ vay hiện tại ({ws_tax} - {ctx.company_name})."
            )
        elif (
            report_company_name
            and ctx.company_name
            and report_company_name.casefold() != ctx.company_name.strip().casefold()
        ):
            identity_mismatch_warning = True
            warning_message = (
                f"Cảnh báo chưa xác minh định danh: Tên doanh nghiệp trên báo cáo CIC ({report_company_name}) "
                f"không khớp với tên doanh nghiệp trong hồ sơ vay hiện tại ({ctx.company_name})."
            )

        stored_payload: dict[str, Any] = (
            dict(report_dict)
            if report_dict is not None
            else {"found": False, "tax_code": lookup_tax}
        )
        if identity_mismatch_warning:
            stored_payload["identity_mismatch_warning"] = True
            stored_payload["warning_message"] = warning_message

        record = await self.record_query(
            workspace_id=workspace_id,
            system_code="CIC",
            lookup_key=lookup_tax,
            user_id=user_id,
            response_result=stored_payload,
            response_status=response_status,
        )

        return DirectCicQueryOut(
            record_id=record.record_id or uuid.uuid4(),
            workspace_id=workspace_id,
            system_code="CIC",
            lookup_key=lookup_tax,
            workspace_tax_code=ws_tax,
            workspace_company_name=ctx.company_name,
            queried_at=record.queried_at or datetime.now(UTC),
            response_status=response_status,
            identity_mismatch_warning=identity_mismatch_warning,
            warning_message=warning_message,
            report=report_dict,
        )

    async def query_t24_direct(
        self,
        *,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        requested_cif: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> DirectT24QueryOut:
        """UC-05a: Chuyên viên tra cứu trực tiếp dữ liệu Core Banking T24 theo mã CIF và khoảng thời gian.
        - Kiểm tra `end_date >= start_date`.
        - Kiểm tra lệch định danh `identity_mismatch_warning` nếu CIF tra cứu khác CIF hồ sơ.
        - Ghi bản ghi kiểm toán bất biến `ExternalQueryRecord` với `user_id` (`run_id = None`).
        """
        if start_date is not None and end_date is not None and end_date < start_date:
            raise BadRequestError("Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu.")

        ctx = await self.get_workspace_context(workspace_id)
        lookup_cif = (requested_cif or ctx.cif_code or "").strip()
        if not lookup_cif:
            raise BadRequestError(
                "Doanh nghiệp trong hồ sơ chưa có mã CIF. Vui lòng nhập Mã CIF (cif_code) để tra cứu T24."
            )

        try:
            accounts_raw = await self.gateway.t24.get_accounts(
                lookup_cif, start=start_date, end=end_date
            )
        except ExternalSourceError as exc:
            err_status = (
                "TIMEOUT"
                if "timeout" in str(exc).lower() or isinstance(exc, CircuitOpenError)
                else "FAILED"
            )
            await self.record_query(
                workspace_id=workspace_id,
                system_code="T24",
                lookup_key=lookup_cif,
                user_id=user_id,
                response_result={"error": str(exc), "cif_code": lookup_cif},
                response_status=err_status,
                start_date=start_date,
                end_date=end_date,
            )
            raise
        except Exception as exc:
            await self.record_query(
                workspace_id=workspace_id,
                system_code="T24",
                lookup_key=lookup_cif,
                user_id=user_id,
                response_result={"error": str(exc), "cif_code": lookup_cif},
                response_status="FAILED",
                start_date=start_date,
                end_date=end_date,
            )
            raise ExternalSourceError(
                "T24", f"Không thể truy vấn hệ thống Core Banking T24: {exc}"
            ) from exc

        accounts_list: list[dict[str, Any]] = [
            acc.model_dump(mode="json") if hasattr(acc, "model_dump") else dict(acc)
            for acc in (accounts_raw or [])
        ]
        summary_stats = _summarize_t24_accounts(accounts_list)
        response_status = "SUCCESS" if accounts_list else "NOT_FOUND"

        ws_cif = (ctx.cif_code or "").strip() or None
        identity_mismatch_warning = bool(ws_cif and lookup_cif != ws_cif)
        warning_message: str | None = None
        if identity_mismatch_warning:
            warning_message = (
                f"Cảnh báo chưa xác minh định danh: Mã CIF tra cứu ({lookup_cif}) "
                f"không khớp với mã CIF của doanh nghiệp trong hồ sơ vay hiện tại ({ws_cif} - {ctx.company_name})."
            )

        stored_payload: dict[str, Any] = {
            "cif_code": lookup_cif,
            "summary": summary_stats,
            "accounts": accounts_list,
        }
        if identity_mismatch_warning:
            stored_payload["identity_mismatch_warning"] = True
            stored_payload["warning_message"] = warning_message

        record = await self.record_query(
            workspace_id=workspace_id,
            system_code="T24",
            lookup_key=lookup_cif,
            user_id=user_id,
            response_result=stored_payload,
            response_status=response_status,
            start_date=start_date,
            end_date=end_date,
        )

        return DirectT24QueryOut(
            record_id=record.record_id or uuid.uuid4(),
            workspace_id=workspace_id,
            system_code="T24",
            lookup_key=lookup_cif,
            workspace_cif_code=ws_cif,
            workspace_company_name=ctx.company_name,
            start_date=start_date,
            end_date=end_date,
            queried_at=record.queried_at or datetime.now(UTC),
            response_status=response_status,
            identity_mismatch_warning=identity_mismatch_warning,
            warning_message=warning_message,
            summary=summary_stats,
            accounts=accounts_list,
        )

    async def get_record_detail_for_workspace(
        self,
        workspace_id: uuid.UUID,
        record_id: uuid.UUID,
    ) -> ExternalQueryRecordDetailOut:
        """UC-07: Lấy chi tiết 1 bản ghi `ExternalQueryRecord` để hiển thị khi bấm vào mã trích dẫn `[1]`, `[2]`."""
        stmt = (
            select(ExternalQueryRecord, ExternalSourceSystem)
            .join(
                ExternalSourceSystem,
                ExternalSourceSystem.external_source_system_id
                == ExternalQueryRecord.external_source_system_id,
            )
            .where(ExternalQueryRecord.record_id == record_id)
        )
        row = (await self.session.execute(stmt)).first()
        if row is None:
            raise NotFoundError("Không tìm thấy bản ghi truy vấn hệ thống ngoài.")

        record, system = row
        if record.workspace_id != workspace_id:
            raise ForbiddenError("Bản ghi truy vấn không thuộc phạm vi hồ sơ vay hiện tại.")

        initiated_by = "ANALYST" if record.user_id is not None else "AI_AGENT"
        return ExternalQueryRecordDetailOut(
            record_id=record.record_id,
            workspace_id=record.workspace_id,
            system_code=system.system_code,
            system_name=system.system_name,
            user_id=record.user_id,
            run_id=record.run_id,
            initiated_by=initiated_by,
            lookup_key=record.lookup_key,
            response_status=record.response_status,
            response_result=record.response_result,
            queried_at=record.queried_at,
            start_date=record.start_date,
            end_date=record.end_date,
        )

    # ------------------------------------------------------------------
    # UC-04 Audit Log — 4 public method (wrap 4 hàm repository enriched)
    # KHÔNG sửa list_records() cũ.
    # ------------------------------------------------------------------

    async def list_records_enriched(self, f: AuditLogFilter) -> list[Any]:
        """Trả danh sách Row enriched (có JOIN users/workspaces/companies)."""
        from app.modules.audit.dtos.audit import AuditLogFilter  # noqa: F401, PLC0415 (type only)
        return await self.records.search_enriched(f)

    async def count_records_enriched(self, f: AuditLogFilter) -> int:
        """Đếm tổng bản ghi theo filter, dùng cho pagination."""
        return await self.records.count_enriched(f)

    async def summary_records_enriched(self, f: AuditLogFilter) -> dict[str, Any]:
        """Thống kê by_system, by_actor, by_status theo filter."""
        return await self.records.summary_enriched(f)

    async def get_record_detail_admin(self, record_id: uuid.UUID) -> Any | None:
        """Chi tiết 1 bản ghi cho Admin (có response_result + run_turn)."""
        return await self.records.get_detail(record_id)

