"""Công cụ `query_t24` — Tra cứu dữ liệu Core Banking Temenos T24 theo mã CIF (kèm ghi vết kiểm toán UC-04)."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ExternalSourceError
from app.infrastructure.database import session_scope
from app.infrastructure.external import ExternalGateway, get_external_gateway
from app.modules.credit.models import Company, CreditApplication
from app.modules.external_query.services.external_query_service import ExternalQueryService
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.workspace.models import Workspace

SessionScopeFactory = Callable[[], AbstractAsyncContextManager[AsyncSession]]


def _parse_iso_date(raw_val: Any, field_name: str) -> tuple[date | None, str | None]:
    """Parse chuỗi ngày định dạng `YYYY-MM-DD`. Trả về `(date_obj, error_msg)`."""
    if raw_val is None:
        return None, None
    cleaned = str(raw_val).strip()
    if not cleaned:
        return None, None
    try:
        return date.fromisoformat(cleaned), None
    except ValueError:
        return None, f"Tham số '{field_name}' không đúng định dạng YYYY-MM-DD: '{cleaned}'."


def _to_decimal(val: Any) -> Decimal:
    """Chuyển đổi giá trị số sang `Decimal` an toàn."""
    if val is None:
        return Decimal("0")
    try:
        return Decimal(str(val))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0")


def _summarize_t24_accounts(
    cif_code: str,
    accounts_list: list[dict[str, Any]],
) -> tuple[dict[str, Any], str]:
    """Tổng hợp số dư, tổng giao dịch CREDIT/DEBIT và tạo `summary_quote` cho trích dẫn T24."""
    total_balance = Decimal("0")
    total_credit_tx = Decimal("0")
    total_debit_tx = Decimal("0")
    tx_count = 0

    for acc in accounts_list:
        total_balance += _to_decimal(acc.get("balance"))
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

    summary = {
        "account_count": len(accounts_list),
        "total_balance": str(total_balance),
        "total_credit_transactions": str(total_credit_tx),
        "total_debit_transactions": str(total_debit_tx),
        "transaction_count": tx_count,
    }

    if not accounts_list:
        quote = f"Dữ liệu Core Banking T24 (CIF {cif_code}): Không tìm thấy tài khoản thanh toán/tiền gửi."
    else:
        parts = [
            f"{len(accounts_list)} tài khoản",
            f"Tổng số dư {int(total_balance):,} VND",
        ]
        first_acc = accounts_list[0]
        if first_acc.get("credit_turnover_12m") is not None:
            ct_12m = _to_decimal(first_acc.get("credit_turnover_12m"))
            parts.append(f"Doanh số ghi Có 12T {int(ct_12m):,} VND")
        elif total_credit_tx > 0:
            parts.append(f"Tổng phát sinh Có {int(total_credit_tx):,} VND")

        if first_acc.get("overdue_days") is not None:
            parts.append(f"Số ngày quá hạn {first_acc.get('overdue_days')}")

        quote = f"Dữ liệu Core Banking T24 (CIF {cif_code}): {', '.join(parts)}."

    return summary, quote


class QueryT24Tool(BaseTool):
    """Tra cứu dữ liệu nội bộ từ hệ thống Core Banking Temenos T24 theo mã `cif_code`."""

    name = "query_t24"
    description = (
        "Tra cứu dữ liệu nội bộ từ hệ thống Core Banking Temenos T24 của doanh nghiệp theo mã `cif_code` "
        "(số dư tài khoản CASA, doanh số ghi Có/ghi Nợ, hạn mức tín dụng nội bộ, hợp đồng vay hiện hữu, "
        "số ngày quá hạn và lịch sử giao dịch). Trả về dữ liệu T24 kèm `record_id` để trích dẫn."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "cif_code": {
                "type": "string",
                "description": (
                    "Mã CIF khách hàng trên T24. Nếu bỏ trống, tự động lấy `cif_code` "
                    "của doanh nghiệp trong hồ sơ hiện tại."
                ),
            },
            "start_date": {
                "type": "string",
                "description": "Lọc giao dịch từ ngày (định dạng YYYY-MM-DD, tùy chọn).",
            },
            "end_date": {
                "type": "string",
                "description": "Lọc giao dịch đến ngày (định dạng YYYY-MM-DD, tùy chọn).",
            },
        },
        "additionalProperties": False,
    }
    read_only = True

    def __init__(
        self,
        workspace_id: uuid.UUID,
        *,
        run_id: uuid.UUID | None = None,
        gateway: ExternalGateway | None = None,
        session_factory: SessionScopeFactory | None = None,
    ) -> None:
        self.workspace_id = workspace_id
        self.run_id = run_id
        self._gateway = gateway
        self._session_factory: SessionScopeFactory = session_factory or session_scope

    def _get_gateway(self) -> ExternalGateway:
        return self._gateway or get_external_gateway()

    async def run(self, **kwargs: Any) -> ToolResult:
        requested_cif = str(kwargs.get("cif_code") or "").strip()

        start_dt, start_err = _parse_iso_date(kwargs.get("start_date"), "start_date")
        if start_err:
            return ToolResult(content={"error": start_err}, is_error=True)

        end_dt, end_err = _parse_iso_date(kwargs.get("end_date"), "end_date")
        if end_err:
            return ToolResult(content={"error": end_err}, is_error=True)

        # Kiểm tra ck_eqr_date_range: end_date >= start_date
        if start_dt is not None and end_dt is not None and end_dt < start_dt:
            return ToolResult(
                content={
                    "error": (
                        f"Khoảng thời gian không hợp lệ: 'end_date' ({end_dt.isoformat()}) "
                        f"phải lớn hơn hoặc bằng 'start_date' ({start_dt.isoformat()})."
                    )
                },
                is_error=True,
            )

        async with self._session_factory() as session:
            stmt = (
                select(Company)
                .join(CreditApplication, CreditApplication.company_id == Company.company_id)
                .join(Workspace, Workspace.credit_application_id == CreditApplication.application_id)
                .where(Workspace.workspace_id == self.workspace_id)
            )
            company = await session.scalar(stmt)
            if company is None:
                return ToolResult(
                    content={"error": "Không tìm thấy hồ sơ doanh nghiệp của workspace hiện tại."},
                    is_error=True,
                )

            company_cif = (company.cif_code or "").strip()
            company_tax_code = (company.tax_code or "").strip()

            if not company_cif:
                return ToolResult(
                    content={"error": "Doanh nghiệp trong hồ sơ hiện tại chưa được cấp mã CIF (cif_code) trên T24."},
                    is_error=True,
                )

            # Kiểm tra Guardrail Định danh (UC-05a / Cross-Workspace Isolation):
            # Cho phép bỏ trống, truyền đúng cif_code, hoặc nếu LLM lỡ truyền tax_code của chính công ty
            # thì tự động chuyển sang company_cif để tra cứu mượt mà.
            if requested_cif and requested_cif != company_cif and requested_cif != company_tax_code:
                return ToolResult(
                    content={
                        "error": (
                            f"Mã CIF yêu cầu ('{requested_cif}') không khớp với doanh nghiệp "
                            f"của hồ sơ đang thẩm định ('{company_cif}'). "
                            "Chỉ được phép tra cứu T24 của doanh nghiệp thuộc Workspace hiện tại."
                        )
                    },
                    is_error=True,
                )

            lookup_cif = company_cif
            gateway = self._get_gateway()

            try:
                accounts = await gateway.t24.get_accounts(lookup_cif, start=start_dt, end=end_dt)
            except (ExternalSourceError, Exception) as exc:
                error_payload = {"error": str(exc), "cif_code": lookup_cif}
                if self.run_id is not None:
                    try:
                        await ExternalQueryService(session, gateway=gateway).record_query(
                            workspace_id=self.workspace_id,
                            system_code="T24",
                            lookup_key=lookup_cif,
                            run_id=self.run_id,
                            response_result=error_payload,
                            response_status="FAILED",
                            start_date=start_dt,
                            end_date=end_dt,
                        )
                    except Exception:
                        pass
                return ToolResult(
                    content={
                        "error": f"Không thể truy vấn hệ thống Core Banking T24: {exc}",
                        "system_code": "T24",
                        "cif_code": lookup_cif,
                    },
                    is_error=True,
                )

            accounts_list = [acc.model_dump(mode="json") for acc in (accounts or [])]
            summary_stats, summary_quote = _summarize_t24_accounts(lookup_cif, accounts_list)
            accounts_payload = {
                "cif_code": lookup_cif,
                "accounts": accounts_list,
                "summary": summary_stats,
            }

            record_id: uuid.UUID
            if self.run_id is not None:
                record = await ExternalQueryService(session, gateway=gateway).record_query(
                    workspace_id=self.workspace_id,
                    system_code="T24",
                    lookup_key=lookup_cif,
                    run_id=self.run_id,
                    response_result=accounts_payload,
                    response_status="SUCCESS",
                    start_date=start_dt,
                    end_date=end_dt,
                )
                record_id = record.record_id or uuid.uuid4()
            else:
                record_id = uuid.uuid4()

            sources = [
                {
                    "external_query_record_id": str(record_id),
                    "record_id": str(record_id),
                    "system_code": "T24",
                    "lookup_key": lookup_cif,
                    "summary_quote": summary_quote,
                    "response_status": "SUCCESS",
                }
            ]

            return ToolResult(
                content={
                    "record_id": str(record_id),
                    "system_code": "T24",
                    "cif_code": lookup_cif,
                    "company_name": company.company_name,
                    "start_date": start_dt.isoformat() if start_dt else None,
                    "end_date": end_dt.isoformat() if end_dt else None,
                    "summary": summary_stats,
                    "accounts": accounts_list,
                },
                sources=sources,
            )
