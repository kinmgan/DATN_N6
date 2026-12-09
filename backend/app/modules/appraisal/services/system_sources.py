"""Lấy giá trị field `SYSTEM` bằng code (mục 2.6a), chạy trước lượt điều tra.

Chỉ đọc dữ liệu đã có trong CSDL: LOS đã đồng bộ, snapshot CIC/T24 mới nhất của hồ sơ.
KHÔNG gọi hệ thống ngoài từ worker. Chưa có snapshot -> ô trống kèm cờ `NO_SNAPSHOT:<nguồn>`.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.appraisal.models.template import AppraisalField
from app.modules.credit.models import Company, CreditApplication
from app.modules.external_query.services.external_query_service import ExternalQueryService
from app.modules.workspace.models import Workspace

FLAG_NO_SNAPSHOT = "NO_SNAPSHOT"
FLAG_CIC_ID_MISMATCH = "CIC_ID_MISMATCH"

_LOS_COMPANY_ATTRS = (
    "company_name",
    "tax_code",
    "company_type",
    "legal_representative",
    "business_address",
    "industry",
    "established_date",
    "charter_capital",
)
_LOS_APPLICATION_ATTRS = ("requested_amount", "loan_term_months", "loan_purpose", "facility_type", "has_collateral")


@dataclass(slots=True)
class SystemCell:
    field_id: uuid.UUID
    row_index: int | None
    raw: str  # đã ở dạng chuỗi chuẩn cho `value_normalizer.normalize`


@dataclass(slots=True)
class SystemResult:
    cells: list[SystemCell] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)


def _to_raw(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, date):
        return value.isoformat()[:10]
    if isinstance(value, Decimal):
        # Numeric(20,2) trả "100.00"; tiền chuẩn là số nguyên đồng
        return str(int(value)) if value == value.to_integral_value() else str(value)
    return str(value).strip()


def _decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


def _money_raw(value: Any) -> str:
    number = _decimal(value)
    return "" if number is None else str(int(number.to_integral_value()))


def _sum_money(items: Sequence[Any]) -> str:
    numbers = [n for n in (_decimal(i) for i in items) if n is not None]
    return _money_raw(sum(numbers, Decimal(0))) if numbers else ""


def cic_single(report: dict[str, Any], key: str) -> str:
    if key == "cic.total_debt":
        if report.get("total_outstanding_debt_vnd") is not None:
            return _money_raw(report["total_outstanding_debt_vnd"])
        return _sum_money([d.get("balance") for d in report.get("debts") or [] if isinstance(d, dict)])
    return _to_raw(report.get(key.removeprefix("cic.")))


def _transactions_12m(accounts: Sequence[dict[str, Any]], direction: str, as_of: date) -> str:
    since = as_of - timedelta(days=365)
    amounts: list[Any] = []
    for account in accounts:
        for tx in account.get("transactions") or []:
            if not isinstance(tx, dict) or str(tx.get("direction") or "").upper() != direction:
                continue
            try:
                booked = date.fromisoformat(str(tx.get("date"))[:10])
            except ValueError:
                continue
            if booked > since:
                amounts.append(tx.get("amount"))
    return _sum_money(amounts)


def t24_single(accounts: Sequence[dict[str, Any]], key: str, as_of: date) -> str:
    if key == "t24.total_balance":
        return _sum_money([a.get("balance") for a in accounts])
    if key == "t24.total_credit_12m":
        # T24 có thể trả sẵn doanh số 12 tháng; không có thì cộng từ giao dịch
        turnover = _sum_money([a.get("credit_turnover_12m") for a in accounts])
        return turnover or _transactions_12m(accounts, "CREDIT", as_of)
    if key == "t24.total_debit_12m":
        return _transactions_12m(accounts, "DEBIT", as_of)
    return ""


def list_cell(item: dict[str, Any], key: str) -> str:
    attr = key.rsplit(".", 1)[1]
    value = item.get(attr)
    return _money_raw(value) if attr == "balance" else _to_raw(value)


async def collect_system_values(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    fields: Sequence[AppraisalField],
    *,
    external: ExternalQueryService | None = None,
) -> SystemResult:
    """Giá trị của mọi field `SYSTEM` trong `fields`. Section `LIST`: mỗi phần tử của danh sách gốc là một dòng."""
    result = SystemResult()
    wanted = [f for f in fields if f.source_key]
    if not wanted:
        return result

    prefixes = {f.source_key.split(".", 1)[0] for f in wanted}
    row = (
        await session.execute(
            select(CreditApplication, Company)
            .join(Company, Company.company_id == CreditApplication.company_id)
            .join(Workspace, Workspace.credit_application_id == CreditApplication.application_id)
            .where(Workspace.workspace_id == workspace_id)
        )
    ).first()
    application, company = row if row is not None else (None, None)

    snapshots = None
    if prefixes & {"cic", "t24"}:
        service = external or ExternalQueryService(session)
        snapshots = await service.get_latest_workspace_snapshots(workspace_id)

    cic = snapshots.cic if snapshots else None
    t24 = snapshots.t24 if snapshots else None
    cic_report = (cic.report or {}) if cic is not None else None
    if "cic" in prefixes:
        if cic_report is None:
            result.flags.append(f"{FLAG_NO_SNAPSHOT}:cic")
        elif cic.identity_mismatch_warning:
            result.flags.append(FLAG_CIC_ID_MISMATCH)
    if "t24" in prefixes and t24 is None:
        result.flags.append(f"{FLAG_NO_SNAPSHOT}:t24")

    for f in wanted:
        key = f.source_key
        if key.startswith("los."):
            attr = key.removeprefix("los.")
            source = company if attr in _LOS_COMPANY_ATTRS else application if attr in _LOS_APPLICATION_ATTRS else None
            value = getattr(source, attr, None) if source is not None else None
            result.cells.append(SystemCell(f.field_id, None, _to_raw(value)))
        elif key.startswith("cic.debts."):
            for index, item in enumerate((cic_report or {}).get("debts") or []):
                if isinstance(item, dict):
                    result.cells.append(SystemCell(f.field_id, index, list_cell(item, key)))
        elif key.startswith("t24.accounts."):
            for index, item in enumerate(t24.accounts if t24 else []):
                result.cells.append(SystemCell(f.field_id, index, list_cell(item, key)))
        elif key.startswith("cic."):
            raw = cic_single(cic_report, key) if cic_report is not None else ""
            result.cells.append(SystemCell(f.field_id, None, raw))
        elif key.startswith("t24."):
            raw = t24_single(t24.accounts, key, t24.queried_at.date()) if t24 is not None else ""
            result.cells.append(SystemCell(f.field_id, None, raw))
    return result
