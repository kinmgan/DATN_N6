from __future__ import annotations

import logging
import re
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING, Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    BadRequestError,
    CicConfirmationRequiredError,
    CircuitOpenError,
    ExternalQuotaExceededError,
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
    WorkspaceLatestExternalQueriesOut,
)
from app.modules.external_query.models import ExternalQueryRecord, ExternalSourceSystem
from app.modules.external_query.repositories.external_query_repository import (
    ExternalQueryRecordRepository,
    ExternalSourceSystemRepository,
)
from app.modules.workspace.models import Workspace

if TYPE_CHECKING:
    from app.modules.audit.dtos.audit import AuditLogFilter


_PAREN_SEGMENT_RE = re.compile(r"\([^)]*\)")
_NON_ALNUM_RE = re.compile(r"[^\w\s]", re.UNICODE)
_WHITESPACE_RE = re.compile(r"\s+")
_COMPANY_TYPE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:ctcp|cty\s+cp|công\s+ty\s+cp)\b"), "công ty cổ phần"),
    (re.compile(r"\b(?:cty\s+tnhh|ct\s+tnhh|công\s+ty\s+trách\s+nhiệm\s+hữu\s+hạn)\b"), "công ty tnhh"),
)


def _normalize_company_name(name: str) -> str:
    """Chuẩn hóa tên DN để đối chiếu CIC vs LOS (bỏ tên viết tắt trong ngoặc, chuẩn hóa CTCP/TNHH)."""
    text = unicodedata.normalize("NFC", name).casefold()
    text = _PAREN_SEGMENT_RE.sub(" ", text)
    text = _NON_ALNUM_RE.sub(" ", text)
    text = _WHITESPACE_RE.sub(" ", text).strip()
    for pattern, replacement in _COMPANY_TYPE_PATTERNS:
        text = pattern.sub(replacement, text)
    return _WHITESPACE_RE.sub(" ", text).strip()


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


logger = logging.getLogger(__name__)

_VN_TZ = timezone(timedelta(hours=7))  # mốc "ngày" của hạn mức (không phụ thuộc tzdata)


@dataclass(frozen=True)
class AgentCicResult:
    """Kết quả CIC cho AI Agent: `payload` là báo cáo (hoặc `{"found": False, ...}`)."""

    record_id: uuid.UUID
    payload: dict[str, Any]
    queried_at: datetime
    response_status: str
    is_cached: bool


@dataclass(frozen=True)
class AgentT24Result:
    """Kết quả T24 cho AI Agent: `accounts`/`summary` đã lọc theo khoảng ngày yêu cầu."""

    record_id: uuid.UUID
    accounts: list[dict[str, Any]]
    summary: dict[str, Any]
    queried_at: datetime
    response_status: str
    is_cached: bool


def _parse_tx_date(tx: dict[str, Any]) -> date | None:
    raw = tx.get("date") or tx.get("booking_date") or tx.get("transaction_date")
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    try:
        return date.fromisoformat(str(raw).strip()[:10])
    except ValueError:
        return None


def _filter_t24_accounts_by_date(
    accounts_list: list[dict[str, Any]],
    start_date: date | None,
    end_date: date | None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Lọc `transactions[]` của từng tài khoản theo [start_date, end_date] (inclusive) rồi tính lại summary.

    Không có khoảng ngày -> trả bản sao nguyên vẹn. Giao dịch không parse được ngày bị loại khi có lọc.
    Metadata tài khoản (số dư, credit_turnover_12m, overdue_days...) được giữ nguyên.
    """
    if start_date is None and end_date is None:
        copied = [
            {**acc, "transactions": list(acc["transactions"])} if isinstance(acc.get("transactions"), list) else dict(acc)
            for acc in accounts_list
        ]
        return copied, _summarize_t24_accounts(copied)

    filtered: list[dict[str, Any]] = []
    for acc in accounts_list:
        new_acc = dict(acc)
        kept: list[Any] = []
        for tx in acc.get("transactions") or []:
            if not isinstance(tx, dict):
                continue
            tx_date = _parse_tx_date(tx)
            if tx_date is None:
                continue
            if (start_date is None or tx_date >= start_date) and (end_date is None or tx_date <= end_date):
                kept.append(tx)
        new_acc["transactions"] = kept
        filtered.append(new_acc)
    return filtered, _summarize_t24_accounts(filtered)


def _not_sent(exc: Exception) -> dict[str, bool]:
    """Circuit breaker mở: không có request nào rời hệ thống -> không tính vào hạn mức."""
    return {"not_sent": True} if isinstance(exc, CircuitOpenError) else {}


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

    # ------------------------------------------------------------------
    # Helper dùng chung (đọc/ghi snapshot, cảnh báo lệch định danh)
    # ------------------------------------------------------------------

    @staticmethod
    def _cic_identity_check(
        lookup_tax: str,
        ctx: WorkspaceExternalContextOut,
        report_dict: dict[str, Any] | None,
    ) -> tuple[bool, str | None]:
        """UC-05a: đối chiếu MST tra cứu / MST + tên trên báo cáo CIC với hồ sơ vay."""
        ws_tax = (ctx.tax_code or "").strip()
        report_company_name = str(report_dict.get("company_name") or "").strip() if report_dict else ""
        report_tax_code = str(report_dict.get("tax_code") or "").strip() if report_dict else ""

        if lookup_tax != ws_tax or (report_tax_code and report_tax_code != ws_tax):
            return True, (
                f"Cảnh báo chưa xác minh định danh: Mã số thuế tra cứu ({lookup_tax}) "
                f"không khớp với MST doanh nghiệp trong hồ sơ vay hiện tại ({ws_tax} - {ctx.company_name})."
            )
        if (
            report_company_name
            and ctx.company_name
            and _normalize_company_name(report_company_name) != _normalize_company_name(ctx.company_name)
        ):
            return True, (
                f"Cảnh báo chưa xác minh định danh: Tên doanh nghiệp trên báo cáo CIC ({report_company_name}) "
                f"không khớp với tên doanh nghiệp trong hồ sơ vay hiện tại ({ctx.company_name})."
            )
        return False, None

    @staticmethod
    def _t24_identity_check(
        lookup_cif: str, ctx: WorkspaceExternalContextOut
    ) -> tuple[bool, str | None]:
        ws_cif = (ctx.cif_code or "").strip() or None
        if ws_cif and lookup_cif != ws_cif:
            return True, (
                f"Cảnh báo chưa xác minh định danh: Mã CIF tra cứu ({lookup_cif}) "
                f"không khớp với mã CIF của doanh nghiệp trong hồ sơ vay hiện tại ({ws_cif} - {ctx.company_name})."
            )
        return False, None

    @staticmethod
    def _error_status(exc: Exception) -> str:
        return "TIMEOUT" if "timeout" in str(exc).lower() or isinstance(exc, CircuitOpenError) else "FAILED"

    async def _persist_snapshot(
        self,
        *,
        workspace_id: uuid.UUID,
        system_code: str,
        lookup_key: str,
        user_id: uuid.UUID | None,
        run_id: uuid.UUID | None,
        response_result: Any,
        response_status: str,
    ) -> ExternalQueryRecord:
        """Ghi snapshot. Không có actor (user_id=run_id=None, ví dụ Agent chạy không có run) thì trả bản ghi
        tạm KHÔNG lưu DB (giữ hành vi cũ của tool: record_id ngẫu nhiên, không có dòng audit)."""
        if user_id is None and run_id is None:
            return ExternalQueryRecord(
                record_id=uuid.uuid4(),
                workspace_id=workspace_id,
                lookup_key=lookup_key,
                response_result=response_result,
                response_status=response_status,
                queried_at=datetime.now(UTC),
            )
        return await self.record_query(
            workspace_id=workspace_id,
            system_code=system_code,
            lookup_key=lookup_key,
            user_id=user_id,
            run_id=run_id,
            response_result=response_result,
            response_status=response_status,
        )

    async def _check_daily_quota(self, workspace_id: uuid.UUID, system_code: str) -> None:
        """AI-04: chặn trước khi gọi Gateway nếu hồ sơ đã dùng hết hạn mức trong ngày."""
        quota = getattr(get_settings(), f"external_daily_quota_{system_code.lower()}")
        if quota <= 0:
            return
        day_start = datetime.now(_VN_TZ).replace(hour=0, minute=0, second=0, microsecond=0)
        used = await self.records.lock_and_count_calls_since(
            workspace_id=workspace_id, system_code=system_code, since=day_start
        )
        if used >= quota:
            logger.warning(
                "external_quota_exceeded",
                extra={"system": system_code, "workspace_id": str(workspace_id), "used": used},
            )
            raise ExternalQuotaExceededError(
                system_code,
                f"Hồ sơ đã dùng hết hạn mức tra cứu {system_code} hôm nay ({quota} lần). "
                "Vui lòng dùng dữ liệu đã lưu hoặc thử lại vào ngày mai.",
            )

    async def _record_failure(
        self,
        *,
        workspace_id: uuid.UUID,
        system_code: str,
        lookup_key: str,
        user_id: uuid.UUID | None,
        run_id: uuid.UUID | None,
        payload: dict[str, Any],
        status: str,
    ) -> None:
        """Ghi dòng FAILED/TIMEOUT. Đường Agent (user_id=None) ghi best-effort, không làm hỏng lỗi gốc."""
        if user_id is None and run_id is None:
            return
        try:
            await self.record_query(
                workspace_id=workspace_id,
                system_code=system_code,
                lookup_key=lookup_key,
                user_id=user_id,
                run_id=run_id,
                response_result=payload,
                response_status=status,
            )
            # Commit ngay: người gọi sẽ ném lỗi, `get_session` rollback và làm mất dòng nhật ký
            # (mất vết kiểm toán, đồng thời lần gọi lỗi không được tính vào hạn mức).
            await self.session.commit()
        except Exception:
            if user_id is not None:
                raise

    def _build_cic_out_from_record(
        self,
        record: ExternalQueryRecord,
        ctx: WorkspaceExternalContextOut,
        *,
        is_cached: bool = True,
    ) -> DirectCicQueryOut:
        payload = dict(record.response_result) if isinstance(record.response_result, dict) else {}
        payload.pop("identity_mismatch_warning", None)
        payload.pop("warning_message", None)
        report_dict = payload if record.response_status == "SUCCESS" and payload else None
        mismatch, warning = self._cic_identity_check(record.lookup_key, ctx, report_dict)
        return DirectCicQueryOut(
            record_id=record.record_id,
            workspace_id=record.workspace_id,
            system_code="CIC",
            lookup_key=record.lookup_key,
            workspace_tax_code=(ctx.tax_code or "").strip(),
            workspace_company_name=ctx.company_name,
            queried_at=record.queried_at or datetime.now(UTC),
            response_status=record.response_status or "SUCCESS",
            identity_mismatch_warning=mismatch,
            warning_message=warning,
            report=report_dict,
            is_cached=is_cached,
        )

    def _build_t24_out_from_record(
        self,
        record: ExternalQueryRecord,
        ctx: WorkspaceExternalContextOut,
        *,
        start_date: date | None,
        end_date: date | None,
        is_cached: bool = True,
    ) -> DirectT24QueryOut:
        payload = record.response_result if isinstance(record.response_result, dict) else {}
        accounts_all = [a for a in (payload.get("accounts") or []) if isinstance(a, dict)]
        accounts_list, summary = _filter_t24_accounts_by_date(accounts_all, start_date, end_date)
        mismatch, warning = self._t24_identity_check(record.lookup_key, ctx)
        return DirectT24QueryOut(
            record_id=record.record_id or uuid.uuid4(),
            workspace_id=record.workspace_id,
            system_code="T24",
            lookup_key=record.lookup_key,
            workspace_cif_code=(ctx.cif_code or "").strip() or None,
            workspace_company_name=ctx.company_name,
            start_date=start_date,
            end_date=end_date,
            queried_at=record.queried_at or datetime.now(UTC),
            response_status=record.response_status or "SUCCESS",
            identity_mismatch_warning=mismatch,
            warning_message=warning,
            summary=summary,
            accounts=accounts_list,
            is_cached=is_cached,
        )

    async def _find_t24_cached(
        self,
        *,
        workspace_id: uuid.UUID,
        lookup_cif: str,
        start_date: date | None,
        end_date: date | None,
    ) -> ExternalQueryRecord | None:
        """Ưu tiên bản full snapshot; fallback bản ghi cũ (trước khi có cache) khớp đúng khoảng ngày."""
        cached = await self.records.get_latest_usable_record(
            workspace_id=workspace_id,
            system_code="T24",
            lookup_key=lookup_cif,
            full_snapshot_only=True,
        )
        if cached is None and start_date is not None and end_date is not None:
            cached = await self.records.get_latest_usable_record(
                workspace_id=workspace_id,
                system_code="T24",
                lookup_key=lookup_cif,
                exact_range=(start_date, end_date),
            )
        return cached

    async def _fetch_cic_live(
        self,
        *,
        workspace_id: uuid.UUID,
        lookup_tax: str,
        ctx: WorkspaceExternalContextOut,
        user_id: uuid.UUID | None,
        run_id: uuid.UUID | None,
    ) -> tuple[ExternalQueryRecord, DirectCicQueryOut]:
        """Gọi Gateway CIC thật, ghi bản ghi (actor = user_id hoặc run_id) và dựng DTO (is_cached=False)."""
        await self._check_daily_quota(workspace_id, "CIC")
        try:
            report_obj = await self.gateway.cic.get_credit_report(lookup_tax)
        except ExternalSourceError as exc:
            await self._record_failure(
                workspace_id=workspace_id,
                system_code="CIC",
                lookup_key=lookup_tax,
                user_id=user_id,
                run_id=run_id,
                payload={"error": str(exc), "tax_code": lookup_tax, **_not_sent(exc)},
                status=self._error_status(exc),
            )
            raise
        except Exception as exc:
            await self._record_failure(
                workspace_id=workspace_id,
                system_code="CIC",
                lookup_key=lookup_tax,
                user_id=user_id,
                run_id=run_id,
                payload={"error": str(exc), "tax_code": lookup_tax},
                status="FAILED",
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

        mismatch, warning = self._cic_identity_check(lookup_tax, ctx, report_dict)
        stored_payload: dict[str, Any] = (
            dict(report_dict) if report_dict is not None else {"found": False, "tax_code": lookup_tax}
        )
        if mismatch:
            stored_payload["identity_mismatch_warning"] = True
            stored_payload["warning_message"] = warning

        record = await self._persist_snapshot(
            workspace_id=workspace_id,
            system_code="CIC",
            lookup_key=lookup_tax,
            user_id=user_id,
            run_id=run_id,
            response_result=stored_payload,
            response_status=response_status,
        )
        out = DirectCicQueryOut(
            record_id=record.record_id or uuid.uuid4(),
            workspace_id=workspace_id,
            system_code="CIC",
            lookup_key=lookup_tax,
            workspace_tax_code=(ctx.tax_code or "").strip(),
            workspace_company_name=ctx.company_name,
            queried_at=record.queried_at or datetime.now(UTC),
            response_status=response_status,
            identity_mismatch_warning=mismatch,
            warning_message=warning,
            report=report_dict,
            is_cached=False,
        )
        return record, out

    async def _fetch_t24_live(
        self,
        *,
        workspace_id: uuid.UUID,
        lookup_cif: str,
        ctx: WorkspaceExternalContextOut,
        start_date: date | None,
        end_date: date | None,
        user_id: uuid.UUID | None,
        run_id: uuid.UUID | None,
    ) -> tuple[ExternalQueryRecord, DirectT24QueryOut]:
        """Gọi Gateway T24 thật, LUÔN lấy & lưu full snapshot (start=None, end=None); sau đó lọc ngày
        in-memory để trả về đúng khoảng yêu cầu (is_cached=False)."""
        await self._check_daily_quota(workspace_id, "T24")
        try:
            accounts_raw = await self.gateway.t24.get_accounts(lookup_cif, start=None, end=None)
        except ExternalSourceError as exc:
            await self._record_failure(
                workspace_id=workspace_id,
                system_code="T24",
                lookup_key=lookup_cif,
                user_id=user_id,
                run_id=run_id,
                payload={"error": str(exc), "cif_code": lookup_cif, **_not_sent(exc)},
                status=self._error_status(exc),
            )
            raise
        except Exception as exc:
            await self._record_failure(
                workspace_id=workspace_id,
                system_code="T24",
                lookup_key=lookup_cif,
                user_id=user_id,
                run_id=run_id,
                payload={"error": str(exc), "cif_code": lookup_cif},
                status="FAILED",
            )
            raise ExternalSourceError(
                "T24", f"Không thể truy vấn hệ thống Core Banking T24: {exc}"
            ) from exc

        full_accounts: list[dict[str, Any]] = [
            acc.model_dump(mode="json") if hasattr(acc, "model_dump") else dict(acc)
            for acc in (accounts_raw or [])
        ]
        full_summary = _summarize_t24_accounts(full_accounts)
        response_status = "SUCCESS" if full_accounts else "NOT_FOUND"
        mismatch, warning = self._t24_identity_check(lookup_cif, ctx)

        stored_payload: dict[str, Any] = {
            "cif_code": lookup_cif,
            "summary": full_summary,
            "accounts": full_accounts,
        }
        if mismatch:
            stored_payload["identity_mismatch_warning"] = True
            stored_payload["warning_message"] = warning

        record = await self._persist_snapshot(
            workspace_id=workspace_id,
            system_code="T24",
            lookup_key=lookup_cif,
            user_id=user_id,
            run_id=run_id,
            response_result=stored_payload,
            response_status=response_status,
        )
        out = self._build_t24_out_from_record(
            record, ctx, start_date=start_date, end_date=end_date, is_cached=False
        )
        return record, out

    # ------------------------------------------------------------------
    # API Chuyên viên (Cache-First + force_refresh)
    # ------------------------------------------------------------------

    async def query_cic_direct(
        self,
        *,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        requested_tax_code: str | None = None,
        force_refresh: bool = False,
    ) -> DirectCicQueryOut:
        """UC-05a: Chuyên viên tra cứu trực tiếp báo cáo tín dụng CIC theo MST.
        - Không truyền `requested_tax_code` -> dùng `tax_code` của doanh nghiệp trong Workspace.
        - `force_refresh=False`: ưu tiên bản snapshot SUCCESS/NOT_FOUND mới nhất trong DB (không gọi Gateway,
          không ghi dòng mới). Chỉ gọi live khi chưa có snapshot.
        - `force_refresh=True`: gọi live CIC và ghi `ExternalQueryRecord` mới (`user_id`, `run_id = None`).
        - Lệch MST/tên so với hồ sơ -> `identity_mismatch_warning = True`.
        """
        ctx = await self.get_workspace_context(workspace_id)
        lookup_tax = (requested_tax_code or ctx.tax_code or "").strip()
        if not lookup_tax:
            raise BadRequestError("Vui lòng cung cấp Mã số thuế (tax_code) để tra cứu CIC.")

        if not force_refresh:
            cached = await self.records.get_latest_usable_record(
                workspace_id=workspace_id, system_code="CIC", lookup_key=lookup_tax
            )
            if cached is not None:
                return self._build_cic_out_from_record(cached, ctx, is_cached=True)

        _, out = await self._fetch_cic_live(
            workspace_id=workspace_id,
            lookup_tax=lookup_tax,
            ctx=ctx,
            user_id=user_id,
            run_id=None,
        )
        return out

    async def query_t24_direct(
        self,
        *,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        requested_cif: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        force_refresh: bool = False,
    ) -> DirectT24QueryOut:
        """UC-05a: Chuyên viên tra cứu dữ liệu Core Banking T24 theo mã CIF và khoảng thời gian.
        - Kiểm tra `end_date >= start_date`.
        - Snapshot luôn là FULL (start=None, end=None); khoảng ngày được lọc in-memory trên snapshot.
        - `force_refresh=False` + đã có snapshot: đọc DB, không gọi Gateway, không ghi dòng mới.
        - Chưa có snapshot hoặc `force_refresh=True`: gọi live T24, lưu full snapshot (`user_id`, `run_id = None`).
        """
        if start_date is not None and end_date is not None and end_date < start_date:
            raise BadRequestError("Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu.")

        ctx = await self.get_workspace_context(workspace_id)
        lookup_cif = (requested_cif or ctx.cif_code or "").strip()
        if not lookup_cif:
            raise BadRequestError(
                "Doanh nghiệp trong hồ sơ chưa có mã CIF. Vui lòng nhập Mã CIF (cif_code) để tra cứu T24."
            )

        if not force_refresh:
            cached = await self._find_t24_cached(
                workspace_id=workspace_id,
                lookup_cif=lookup_cif,
                start_date=start_date,
                end_date=end_date,
            )
            if cached is not None:
                return self._build_t24_out_from_record(
                    cached, ctx, start_date=start_date, end_date=end_date, is_cached=True
                )

        _, out = await self._fetch_t24_live(
            workspace_id=workspace_id,
            lookup_cif=lookup_cif,
            ctx=ctx,
            start_date=start_date,
            end_date=end_date,
            user_id=user_id,
            run_id=None,
        )
        return out

    async def get_latest_workspace_snapshots(
        self, workspace_id: uuid.UUID
    ) -> WorkspaceLatestExternalQueriesOut:
        """Nạp nhanh khi mở Tab Search: snapshot CIC / T24 mới nhất của hồ sơ. KHÔNG gọi Gateway."""
        ctx = await self.get_workspace_context(workspace_id)
        cic_out: DirectCicQueryOut | None = None
        t24_out: DirectT24QueryOut | None = None

        tax = (ctx.tax_code or "").strip()
        if tax:
            rec = await self.records.get_latest_usable_record(
                workspace_id=workspace_id, system_code="CIC", lookup_key=tax
            )
            if rec is not None:
                cic_out = self._build_cic_out_from_record(rec, ctx, is_cached=True)

        cif = (ctx.cif_code or "").strip()
        if cif:
            rec = await self.records.get_latest_usable_record(
                workspace_id=workspace_id,
                system_code="T24",
                lookup_key=cif,
                full_snapshot_only=True,
            )
            if rec is not None:
                t24_out = self._build_t24_out_from_record(
                    rec, ctx, start_date=None, end_date=None, is_cached=True
                )

        return WorkspaceLatestExternalQueriesOut(workspace_id=workspace_id, cic=cic_out, t24=t24_out)

    async def prefetch_workspace_external_sources(
        self, *, workspace_id: uuid.UUID, actor_user_id: uuid.UUID
    ) -> dict[str, str]:
        """Dùng cho ARQ Worker: kéo sẵn snapshot CIC (theo MST) và T24 (theo CIF) nếu chưa có.
        Best-effort: lỗi nguồn ngoài chỉ được ghi nhận trong kết quả, không ném ra ngoài.
        Giá trị: FETCHED | SKIPPED_CACHED | SKIPPED_NEEDS_CONFIRMATION (chỉ CIC) | SKIPPED_NO_TAX_CODE
        | SKIPPED_NO_CIF | FAILED.
        """
        ctx = await self.get_workspace_context(workspace_id)
        result: dict[str, str] = {}

        tax = (ctx.tax_code or "").strip()
        if not tax:
            result["CIC"] = "SKIPPED_NO_TAX_CODE"
        elif (
            await self.records.get_latest_usable_record(
                workspace_id=workspace_id, system_code="CIC", lookup_key=tax
            )
            is not None
        ):
            result["CIC"] = "SKIPPED_CACHED"
        elif not get_settings().cic_auto_fetch_enabled:
            # AI-09: không kéo sẵn CIC khi chưa có người xác nhận (mặc định ở prod).
            result["CIC"] = "SKIPPED_NEEDS_CONFIRMATION"
        else:
            try:
                await self.query_cic_direct(
                    workspace_id=workspace_id,
                    user_id=actor_user_id,
                    requested_tax_code=tax,
                    force_refresh=True,
                )
                result["CIC"] = "FETCHED"
            except Exception:
                logger.warning("prefetch CIC thất bại workspace=%s", workspace_id, exc_info=True)
                result["CIC"] = "FAILED"

        cif = (ctx.cif_code or "").strip()
        if not cif:
            result["T24"] = "SKIPPED_NO_CIF"
        elif (
            await self.records.get_latest_usable_record(
                workspace_id=workspace_id,
                system_code="T24",
                lookup_key=cif,
                full_snapshot_only=True,
            )
            is not None
        ):
            result["T24"] = "SKIPPED_CACHED"
        else:
            try:
                await self.query_t24_direct(
                    workspace_id=workspace_id,
                    user_id=actor_user_id,
                    requested_cif=cif,
                    force_refresh=True,
                )
                result["T24"] = "FETCHED"
            except Exception:
                logger.warning("prefetch T24 thất bại workspace=%s", workspace_id, exc_info=True)
                result["T24"] = "FAILED"

        return result

    # ------------------------------------------------------------------
    # Dành cho AI Agent (tool query_cic / query_t24) — Cache-First
    # ------------------------------------------------------------------

    async def get_or_fetch_cic_for_agent(
        self,
        *,
        workspace_id: uuid.UUID,
        lookup_tax_code: str,
        run_id: uuid.UUID | None,
    ) -> AgentCicResult:
        """Cache hit: trả snapshot DB (giữ record_id gốc, không gọi Gateway, không ghi dòng mới).
        Cache miss: gọi Gateway 1 lần, ghi `ExternalQueryRecord(run_id=run_id, user_id=None)`.
        Lỗi Gateway được ném lại (tool tự đóng gói lỗi); nếu run_id=None thì không ghi gì vào DB."""
        cached = await self.records.get_latest_usable_record(
            workspace_id=workspace_id, system_code="CIC", lookup_key=lookup_tax_code
        )
        if cached is not None:
            payload = dict(cached.response_result) if isinstance(cached.response_result, dict) else {}
            payload.pop("identity_mismatch_warning", None)
            payload.pop("warning_message", None)
            return AgentCicResult(
                record_id=cached.record_id,
                payload=payload,
                queried_at=cached.queried_at or datetime.now(UTC),
                response_status=cached.response_status or "SUCCESS",
                is_cached=True,
            )

        if not get_settings().cic_auto_fetch_enabled:
            raise CicConfirmationRequiredError("Chưa có dữ liệu CIC cho hồ sơ này, cần chuyên viên xác nhận tra cứu.")

        ctx = await self.get_workspace_context(workspace_id)
        record, out = await self._fetch_cic_live(
            workspace_id=workspace_id,
            lookup_tax=lookup_tax_code,
            ctx=ctx,
            user_id=None,
            run_id=run_id,
        )
        payload = out.report if out.report is not None else {"found": False, "tax_code": lookup_tax_code}
        return AgentCicResult(
            record_id=out.record_id,
            payload=payload,
            queried_at=out.queried_at,
            response_status=out.response_status,
            is_cached=False,
        )

    async def get_or_fetch_t24_for_agent(
        self,
        *,
        workspace_id: uuid.UUID,
        lookup_cif: str,
        run_id: uuid.UUID | None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> AgentT24Result:
        """Cache hit: lấy full snapshot T24, lọc ngày in-memory, giữ record_id gốc.
        Cache miss: gọi Gateway full snapshot (start=None, end=None), ghi `run_id`, rồi lọc ngày."""
        ctx = await self.get_workspace_context(workspace_id)
        cached = await self._find_t24_cached(
            workspace_id=workspace_id,
            lookup_cif=lookup_cif,
            start_date=start_date,
            end_date=end_date,
        )
        if cached is not None:
            out = self._build_t24_out_from_record(
                cached, ctx, start_date=start_date, end_date=end_date, is_cached=True
            )
        else:
            _, out = await self._fetch_t24_live(
                workspace_id=workspace_id,
                lookup_cif=lookup_cif,
                ctx=ctx,
                start_date=start_date,
                end_date=end_date,
                user_id=None,
                run_id=run_id,
            )
        return AgentT24Result(
            record_id=out.record_id,
            accounts=out.accounts,
            summary=out.summary,
            queried_at=out.queried_at,
            response_status=out.response_status,
            is_cached=out.is_cached,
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

