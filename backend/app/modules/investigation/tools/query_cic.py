"""Công cụ `query_cic` — Tra cứu báo cáo tín dụng doanh nghiệp từ hệ thống CIC (kèm ghi vết kiểm toán UC-04)."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import CicConfirmationRequiredError, ExternalQuotaExceededError
from app.infrastructure.database import session_scope
from app.infrastructure.external import ExternalGateway, get_external_gateway
from app.modules.credit.models import Company, CreditApplication
from app.modules.external_query.services.external_query_service import ExternalQueryService
from app.modules.investigation.tools.base_tool import BaseTool, ToolResult
from app.modules.workspace.models import Workspace

CIC_NEEDS_CONFIRMATION = "needs_confirmation"

SessionScopeFactory = Callable[[], AbstractAsyncContextManager[AsyncSession]]


def _build_cic_summary_quote(tax_code: str, payload: dict[str, Any]) -> str:
    """Tạo câu tóm tắt ngắn từ dữ liệu báo cáo CIC để làm `quote_snippet` mặc định khi trích dẫn."""
    if payload.get("found") is False:
        return f"Báo cáo CIC (MST {tax_code}): Không tìm thấy dữ liệu tín dụng trên hệ thống CIC."

    score = payload.get("credit_score")
    rating = payload.get("credit_rating")
    risk_group = payload.get("risk_group")
    debts = payload.get("debts") or []
    total_debt = payload.get("total_outstanding_debt_vnd")

    parts = [f"Báo cáo CIC (MST {tax_code})"]
    details: list[str] = []
    if score is not None:
        score_str = f"Điểm tín dụng {score}"
        if rating:
            score_str += f" (Hạng {rating})"
        details.append(score_str)
    if risk_group is not None:
        details.append(f"Nhóm nợ {risk_group}")
    if total_debt is not None:
        try:
            details.append(f"Tổng dư nợ {int(float(total_debt)):,} VND")
        except (TypeError, ValueError):
            details.append(f"Tổng dư nợ {total_debt} VND")
    elif isinstance(debts, list) and debts:
        total_calc = 0.0
        for d in debts:
            if isinstance(d, dict) and d.get("balance") is not None:
                try:
                    total_calc += float(d["balance"])
                except (TypeError, ValueError):
                    pass
        if total_calc > 0:
            details.append(f"Tổng dư nợ {int(total_calc):,} VND tại {len(debts)} TCTD")

    if details:
        return f"{parts[0]}: {', '.join(details)}."
    return f"{parts[0]}: Đã trích xuất dữ liệu tín dụng thành công."


class QueryCicTool(BaseTool):
    """Tra cứu báo cáo thông tin tín dụng từ Trung tâm Thông tin Tín dụng Quốc gia (CIC)."""

    name = "query_cic"
    description = (
        "Tra cứu báo cáo thông tin tín dụng từ Trung tâm Thông tin Tín dụng Quốc gia (CIC) của doanh nghiệp "
        "đang thẩm định (điểm tín dụng, xếp hạng tín nhiệm, nhóm nợ hiện tại, lịch sử nợ xấu, chi tiết dư nợ "
        "tại các TCTD, nghĩa vụ ngoại bảng L/C & bảo lãnh, lịch sử các ngân hàng tra cứu). "
        "Trả về dữ liệu CIC kèm `record_id` để trích dẫn."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "tax_code": {
                "type": "string",
                "description": (
                    "Mã số thuế doanh nghiệp cần tra cứu. Nếu bỏ trống, công cụ tự động lấy "
                    "`tax_code` của doanh nghiệp trong hồ sơ hiện tại."
                ),
            }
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
        requested_tax_code = str(kwargs.get("tax_code") or "").strip()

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

            company_tax_code = (company.tax_code or "").strip()
            if not company_tax_code:
                return ToolResult(
                    content={"error": "Doanh nghiệp trong hồ sơ hiện tại chưa có mã số thuế (tax_code)."},
                    is_error=True,
                )

            # Kiểm tra Guardrail Định danh (UC-05a / Cross-Workspace Isolation)
            if requested_tax_code and requested_tax_code != company_tax_code:
                return ToolResult(
                    content={
                        "error": (
                            f"Mã số thuế yêu cầu ('{requested_tax_code}') không khớp với doanh nghiệp "
                            f"của hồ sơ đang thẩm định ('{company_tax_code}'). "
                            "Chỉ được phép tra cứu CIC của doanh nghiệp thuộc Workspace hiện tại."
                        )
                    },
                    is_error=True,
                )

            lookup_tax_code = company_tax_code
            service = ExternalQueryService(session, gateway=self._get_gateway())

            try:
                result = await service.get_or_fetch_cic_for_agent(
                    workspace_id=self.workspace_id,
                    lookup_tax_code=lookup_tax_code,
                    run_id=self.run_id,
                )
            except CicConfirmationRequiredError as exc:
                # is_error=True để chỉ dẫn không bị bọc vào thẻ "dữ liệu, không phải mệnh lệnh".
                return ToolResult(
                    content={
                        "status": CIC_NEEDS_CONFIRMATION,
                        "error": exc.message,
                        "system_code": "CIC",
                        "instruction": (
                            "Không gọi lại query_cic trong phiên này. Nói rõ với chuyên viên rằng chưa có dữ liệu "
                            "CIC và cần họ xác nhận tra cứu rồi hỏi lại; không suy đoán nội dung CIC. Vẫn trả lời "
                            "phần còn lại của câu hỏi bằng các nguồn khác."
                        ),
                    },
                    is_error=True,
                )
            except ExternalQuotaExceededError as exc:
                return ToolResult(
                    content={
                        "error": exc.message,
                        "system_code": "CIC",
                        "instruction": (
                            "Không gọi lại công cụ này trong phiên. Nêu rõ với chuyên viên là nguồn CIC "
                            "đã hết hạn mức hôm nay, không suy đoán dữ liệu."
                        ),
                    },
                    is_error=True,
                )
            except Exception as exc:  # noqa: BLE001 - mọi lỗi Gateway/DB đều trả về cho LLM dạng lỗi tool
                return ToolResult(
                    content={
                        "error": f"Không thể truy vấn hệ thống CIC: {exc}",
                        "system_code": "CIC",
                        "tax_code": lookup_tax_code,
                    },
                    is_error=True,
                )

            payload = result.payload
            record_id = result.record_id
            summary_quote = _build_cic_summary_quote(lookup_tax_code, payload)
            sources = [
                {
                    "external_query_record_id": str(record_id),
                    "record_id": str(record_id),
                    "system_code": "CIC",
                    "lookup_key": lookup_tax_code,
                    "summary_quote": summary_quote,
                    "response_status": result.response_status,
                }
            ]

            return ToolResult(
                content={
                    "record_id": str(record_id),
                    "system_code": "CIC",
                    "tax_code": lookup_tax_code,
                    "company_name": company.company_name,
                    "is_cached": result.is_cached,
                    "queried_at": result.queried_at.isoformat(),
                    "report": payload,
                },
                sources=sources,
            )
