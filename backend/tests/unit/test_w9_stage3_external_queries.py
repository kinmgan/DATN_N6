"""Unit tests cho Giai đoạn 3: Backend — API Tra cứu Trực tiếp CIC / T24 & Xem Bản ghi Kiểm toán (UC-05a & UC-07)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest

from app.core.enums import ApplicationStatus, SourceSystemStatus, UserRole, WorkspaceStatus
from app.core.exceptions import (
    BadRequestError,
    ExternalSourceError,
    ForbiddenError,
    NotFoundError,
)
from app.modules.credit.models import Company, CreditApplication
from app.modules.external_query.controllers.external_query_controller import (
    get_external_query_context,
    get_external_query_record_detail,
    query_cic_direct,
    query_t24_direct,
)
from app.modules.external_query.dtos.external_query import (
    CicDirectQueryRequest,
    T24DirectQueryRequest,
)
from app.modules.external_query.models import ExternalQueryRecord, ExternalSourceSystem
from app.modules.external_query.services.external_query_service import ExternalQueryService
from app.modules.identity.models import User
from app.modules.workspace.models import Workspace


class _DummyExecResult:
    def __init__(self, first_row=None):
        self._first_row = first_row

    def first(self):
        return self._first_row


def _build_fixture_objects():
    ws_id = uuid.uuid4()
    app_id = uuid.uuid4()
    company_id = uuid.uuid4()
    analyst_id = uuid.uuid4()
    now = datetime.now(UTC)

    ws = Workspace(
        workspace_id=ws_id,
        credit_application_id=app_id,
        title="Hồ sơ Thép Hòa Bình",
        status=WorkspaceStatus.READY,
        created_at=now,
    )
    company = Company(
        company_id=company_id,
        company_name="Công ty Cổ phần Thép Hoà Bình",
        tax_code="0101234567",
        cif_code="CIF000001",
        legal_representative="Nguyễn Văn A",
        charter_capital=Decimal("150000000000"),
    )
    app = CreditApplication(
        application_id=app_id,
        company_id=company_id,
        requested_amount=Decimal("50000000000"),
        currency="VND",
        loan_term_months=12,
        facility_type="Hạn mức tín dụng ngắn hạn",
        status=ApplicationStatus.ONBOARDED,
        onboard_at=now,
    )
    analyst = User(
        user_id=analyst_id,
        email="analyst@bank.vn",
        password_hash="hashed",
        role=UserRole.ANALYST,
    )
    cic_system = ExternalSourceSystem(
        external_source_system_id=uuid.uuid4(),
        system_name="Trung tâm Thông tin Tín dụng Quốc gia (CIC)",
        system_code="CIC",
        status=SourceSystemStatus.HEALTHY,
    )
    t24_system = ExternalSourceSystem(
        external_source_system_id=uuid.uuid4(),
        system_name="Core Banking Temenos T24",
        system_code="T24",
        status=SourceSystemStatus.HEALTHY,
    )
    return ws, app, company, analyst, cic_system, t24_system, now


@pytest.mark.asyncio
async def test_get_external_query_context_prefills_los_company_data():
    """Kiểm thử `GET /workspaces/{id}/external-queries/context` lấy đúng MST, CIF, hạn mức vay từ LOS."""
    ws, app, company, _, _, _, _ = _build_fixture_objects()

    session = AsyncMock()
    session.execute = AsyncMock(return_value=_DummyExecResult(first_row=(ws, app, company)))

    ctx = await get_external_query_context(ws=ws, session=session)
    assert ctx.workspace_id == ws.workspace_id
    assert ctx.application_id == app.application_id
    assert ctx.company_id == company.company_id
    assert ctx.company_name == "Công ty Cổ phần Thép Hoà Bình"
    assert ctx.tax_code == "0101234567"
    assert ctx.cif_code == "CIF000001"
    assert ctx.legal_representative == "Nguyễn Văn A"
    assert ctx.requested_amount == Decimal("50000000000")
    assert ctx.facility_type == "Hạn mức tín dụng ngắn hạn"

    # Trường hợp workspace không có hồ sơ -> NotFoundError
    session.execute = AsyncMock(return_value=_DummyExecResult(first_row=None))
    with pytest.raises(NotFoundError):
        await get_external_query_context(ws=ws, session=session)


@pytest.mark.asyncio
async def test_query_cic_direct_matching_and_identity_mismatch_and_failure_audit():
    """Kiểm thử `POST /workspaces/{id}/external-queries/cic` (UC-05a):
    1. Tra cứu mặc định (tax_code=None) khớp MST hồ sơ (`0101234567`) -> `identity_mismatch_warning=False`,
       ghi `ExternalQueryRecord` (`user_id=analyst.user_id`, `run_id=None`, `response_status="SUCCESS"`).
    2. Tra cứu MST khác (`0309876543`) -> `identity_mismatch_warning=True` kèm `warning_message` rõ ràng,
       vẫn trả báo cáo và ghi `ExternalQueryRecord`.
    3. Tra cứu MST đúng nhưng báo cáo CIC trả về tên công ty khác -> `identity_mismatch_warning=True`.
    4. Khi hệ thống CIC lỗi (`ExternalSourceError`) -> vẫn ghi `ExternalQueryRecord(response_status="FAILED")`
       trước khi raise lỗi 503.
    """
    ws, app, company, analyst, cic_system, _, now = _build_fixture_objects()

    added_records: list[ExternalQueryRecord] = []

    def _capture_add(obj):
        if isinstance(obj, ExternalQueryRecord):
            if obj.record_id is None:
                obj.record_id = uuid.uuid4()
            if obj.queried_at is None:
                obj.queried_at = now
            added_records.append(obj)

    session = AsyncMock()
    session.execute = AsyncMock(return_value=_DummyExecResult(first_row=(ws, app, company)))
    session.scalar = AsyncMock(return_value=cic_system)
    session.add = _capture_add
    session.flush = AsyncMock()

    # 1. Tra cứu mặc định khớp MST `0101234567` (sử dụng MockCicClient thật từ seed)
    out_match = await query_cic_direct(
        body=CicDirectQueryRequest(tax_code=None),
        ws=ws,
        user=analyst,
        session=session,
    )
    assert out_match.system_code == "CIC"
    assert out_match.lookup_key == "0101234567"
    assert out_match.workspace_tax_code == "0101234567"
    assert out_match.workspace_company_name == "Công ty Cổ phần Thép Hoà Bình"
    assert out_match.response_status == "SUCCESS"
    assert out_match.identity_mismatch_warning is False
    assert out_match.warning_message is None
    assert out_match.report is not None
    assert out_match.report["credit_score"] == 720
    assert out_match.report["risk_group"] == "1"

    assert len(added_records) == 1
    rec_1 = added_records[0]
    assert rec_1.record_id == out_match.record_id
    assert rec_1.workspace_id == ws.workspace_id
    assert rec_1.user_id == analyst.user_id
    assert rec_1.run_id is None
    assert rec_1.lookup_key == "0101234567"
    assert rec_1.response_status == "SUCCESS"

    # 2. Tra cứu MST khác hồ sơ (`0309876543` - Thực phẩm Sao Mai) -> bật cờ `identity_mismatch_warning=True`
    out_mismatch = await query_cic_direct(
        body=CicDirectQueryRequest(tax_code="0309876543"),
        ws=ws,
        user=analyst,
        session=session,
    )
    assert out_mismatch.lookup_key == "0309876543"
    assert out_mismatch.workspace_tax_code == "0101234567"
    assert out_mismatch.response_status == "SUCCESS"
    assert out_mismatch.identity_mismatch_warning is True
    assert out_mismatch.warning_message is not None
    assert "0309876543" in out_mismatch.warning_message
    assert "0101234567" in out_mismatch.warning_message
    assert out_mismatch.report is not None
    assert out_mismatch.report["risk_group"] == "2"

    assert len(added_records) == 2
    rec_2 = added_records[1]
    assert rec_2.user_id == analyst.user_id
    assert rec_2.run_id is None
    assert rec_2.lookup_key == "0309876543"
    assert rec_2.response_result["identity_mismatch_warning"] is True

    # 3. Tra cứu MST đúng nhưng tên doanh nghiệp trên báo cáo CIC bị lệch
    fake_gw_name_diff = AsyncMock()
    fake_gw_name_diff.cic.get_credit_report = AsyncMock(
        return_value={"tax_code": "0101234567", "company_name": "Công ty Cổ phần Thép Khác Tên"}
    )
    svc_name_diff = ExternalQueryService(session, gateway=fake_gw_name_diff)
    out_name_diff = await svc_name_diff.query_cic_direct(
        workspace_id=ws.workspace_id,
        user_id=analyst.user_id,
        requested_tax_code="0101234567",
    )
    assert out_name_diff.identity_mismatch_warning is True
    assert out_name_diff.warning_message is not None
    assert "Tên doanh nghiệp" in out_name_diff.warning_message

    # 4. Khi cổng CIC lỗi (ExternalSourceError) -> Ghi bản ghi FAILED vào DB trước khi ném lỗi
    fake_gw_fail = AsyncMock()
    fake_gw_fail.cic.get_credit_report = AsyncMock(
        side_effect=ExternalSourceError("CIC", "CIC gateway connection refused")
    )
    svc_fail = ExternalQueryService(session, gateway=fake_gw_fail)
    with pytest.raises(ExternalSourceError):
        await svc_fail.query_cic_direct(
            workspace_id=ws.workspace_id,
            user_id=analyst.user_id,
            requested_tax_code="0101234567",
        )
    assert len(added_records) == 4
    rec_fail = added_records[3]
    assert rec_fail.user_id == analyst.user_id
    assert rec_fail.run_id is None
    assert rec_fail.response_status == "FAILED"
    assert "CIC gateway connection refused" in rec_fail.response_result["error"]


@pytest.mark.asyncio
async def test_query_t24_direct_date_filter_mismatch_and_validation():
    """Kiểm thử `POST /workspaces/{id}/external-queries/t24` (UC-05a):
    1. Kiểm tra `end_date < start_date` -> ném `BadRequestError`.
    2. Tra cứu mặc định theo CIF hồ sơ (`CIF000001`) kèm lọc khoảng ngày -> tính tổng số dư CASA,
       tổng giao dịch Có/Nợ chính xác, `identity_mismatch_warning=False`, ghi `ExternalQueryRecord`.
    3. Tra cứu CIF khác (`CIF000002`) -> `identity_mismatch_warning=True` kèm `warning_message`.
    """
    ws, app, company, analyst, _, t24_system, now = _build_fixture_objects()

    added_records: list[ExternalQueryRecord] = []

    def _capture_add(obj):
        if isinstance(obj, ExternalQueryRecord):
            if obj.record_id is None:
                obj.record_id = uuid.uuid4()
            if obj.queried_at is None:
                obj.queried_at = now
            added_records.append(obj)

    session = AsyncMock()
    session.execute = AsyncMock(return_value=_DummyExecResult(first_row=(ws, app, company)))
    session.scalar = AsyncMock(return_value=t24_system)
    session.add = _capture_add
    session.flush = AsyncMock()

    # 1. Khoảng ngày không hợp lệ (end_date < start_date) -> BadRequestError
    with pytest.raises(BadRequestError, match="Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu"):
        await query_t24_direct(
            body=T24DirectQueryRequest(
                cif_code="CIF000001",
                start_date=date(2026, 9, 1),
                end_date=date(2026, 8, 1),
            ),
            ws=ws,
            user=analyst,
            session=session,
        )

    # 2. Tra cứu mặc định CIF000001 trong tháng 08/2026
    out_t24 = await query_t24_direct(
        body=T24DirectQueryRequest(
            cif_code=None,
            start_date=date(2026, 8, 1),
            end_date=date(2026, 8, 31),
        ),
        ws=ws,
        user=analyst,
        session=session,
    )
    assert out_t24.system_code == "T24"
    assert out_t24.lookup_key == "CIF000001"
    assert out_t24.workspace_cif_code == "CIF000001"
    assert out_t24.workspace_company_name == "Công ty Cổ phần Thép Hoà Bình"
    assert out_t24.start_date == date(2026, 8, 1)
    assert out_t24.end_date == date(2026, 8, 31)
    assert out_t24.response_status == "SUCCESS"
    assert out_t24.identity_mismatch_warning is False
    assert out_t24.warning_message is None
    assert len(out_t24.accounts) == 1
    assert out_t24.summary["account_count"] == 1
    assert Decimal(out_t24.summary["total_balance"]) == Decimal("12500000000.00")
    # Trong tháng 08/2026 của CIF000001 có 1 giao dịch CREDIT 50 tỷ và 1 giao dịch DEBIT 52 tỷ
    assert out_t24.summary["transaction_count"] == 2
    assert Decimal(out_t24.summary["total_credit_transactions"]) == Decimal("50000000000.00")
    assert Decimal(out_t24.summary["total_debit_transactions"]) == Decimal("52000000000.00")

    assert len(added_records) == 1
    rec_1 = added_records[0]
    assert rec_1.record_id == out_t24.record_id
    assert rec_1.user_id == analyst.user_id
    assert rec_1.run_id is None
    # Snapshot luôn là full (không gắn khoảng ngày); khoảng ngày chỉ lọc in-memory (cache-prefetch Phase 1)
    assert rec_1.start_date is None
    assert rec_1.end_date is None

    # 3. Tra cứu CIF khác hồ sơ (`CIF000002`) -> `identity_mismatch_warning=True`
    out_t24_mismatch = await query_t24_direct(
        body=T24DirectQueryRequest(cif_code="CIF000002"),
        ws=ws,
        user=analyst,
        session=session,
    )
    assert out_t24_mismatch.lookup_key == "CIF000002"
    assert out_t24_mismatch.workspace_cif_code == "CIF000001"
    assert out_t24_mismatch.identity_mismatch_warning is True
    assert out_t24_mismatch.warning_message is not None
    assert "CIF000002" in out_t24_mismatch.warning_message
    assert "CIF000001" in out_t24_mismatch.warning_message
    assert len(added_records) == 2


@pytest.mark.asyncio
async def test_get_external_query_record_detail_uc07_and_idor_protection():
    """Kiểm thử `GET /workspaces/{id}/external-queries/{record_id}` (UC-07):
    - Trả về đúng chi tiết bản ghi (kể cả do `ANALYST` hay `AI_AGENT` tạo).
    - Nếu `record.workspace_id != ws.workspace_id` -> Ném `ForbiddenError` chống IDOR.
    - Nếu `record_id` không tồn tại -> Ném `NotFoundError`.
    """
    ws, _, _, analyst, cic_system, t24_system, now = _build_fixture_objects()

    rec_analyst = ExternalQueryRecord(
        record_id=uuid.uuid4(),
        workspace_id=ws.workspace_id,
        external_source_system_id=cic_system.external_source_system_id,
        user_id=analyst.user_id,
        run_id=None,
        lookup_key="0101234567",
        response_status="SUCCESS",
        response_result={"tax_code": "0101234567", "credit_score": 720},
        queried_at=now,
    )

    run_id = uuid.uuid4()
    rec_agent = ExternalQueryRecord(
        record_id=uuid.uuid4(),
        workspace_id=ws.workspace_id,
        external_source_system_id=t24_system.external_source_system_id,
        user_id=None,
        run_id=run_id,
        lookup_key="CIF000001",
        response_status="SUCCESS",
        response_result={"cif_code": "CIF000001", "accounts": []},
        queried_at=now,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 9, 30),
    )

    foreign_record = ExternalQueryRecord(
        record_id=uuid.uuid4(),
        workspace_id=uuid.uuid4(),  # Workspace khác
        external_source_system_id=cic_system.external_source_system_id,
        user_id=uuid.uuid4(),
        run_id=None,
        lookup_key="0309876543",
        response_status="SUCCESS",
        response_result={"tax_code": "0309876543"},
        queried_at=now,
    )

    session = AsyncMock()

    # 1. Đọc bản ghi do Chuyên viên tra cứu (`initiated_by == "ANALYST"`)
    session.execute = AsyncMock(
        return_value=_DummyExecResult(first_row=(rec_analyst, cic_system))
    )
    detail_1 = await get_external_query_record_detail(
        record_id=rec_analyst.record_id,
        ws=ws,
        session=session,
    )
    assert detail_1.record_id == rec_analyst.record_id
    assert detail_1.workspace_id == ws.workspace_id
    assert detail_1.system_code == "CIC"
    assert detail_1.system_name == cic_system.system_name
    assert detail_1.initiated_by == "ANALYST"
    assert detail_1.user_id == analyst.user_id
    assert detail_1.run_id is None
    assert detail_1.lookup_key == "0101234567"
    assert detail_1.response_result["credit_score"] == 720

    # 2. Đọc bản ghi do AI Agent tra cứu (`initiated_by == "AI_AGENT"`)
    session.execute = AsyncMock(
        return_value=_DummyExecResult(first_row=(rec_agent, t24_system))
    )
    detail_2 = await get_external_query_record_detail(
        record_id=rec_agent.record_id,
        ws=ws,
        session=session,
    )
    assert detail_2.record_id == rec_agent.record_id
    assert detail_2.system_code == "T24"
    assert detail_2.initiated_by == "AI_AGENT"
    assert detail_2.user_id is None
    assert detail_2.run_id == run_id
    assert detail_2.start_date == date(2026, 1, 1)
    assert detail_2.end_date == date(2026, 9, 30)

    # 3. Chống IDOR: Bản ghi thuộc Workspace khác -> ForbiddenError
    session.execute = AsyncMock(
        return_value=_DummyExecResult(first_row=(foreign_record, cic_system))
    )
    with pytest.raises(ForbiddenError, match="Bản ghi truy vấn không thuộc phạm vi hồ sơ vay hiện tại"):
        await get_external_query_record_detail(
            record_id=foreign_record.record_id,
            ws=ws,
            session=session,
        )

    # 4. Bản ghi không tồn tại -> NotFoundError
    session.execute = AsyncMock(return_value=_DummyExecResult(first_row=None))
    with pytest.raises(NotFoundError, match="Không tìm thấy bản ghi truy vấn hệ thống ngoài"):
        await get_external_query_record_detail(
            record_id=uuid.uuid4(),
            ws=ws,
            session=session,
        )


def test_cic_identity_check_normalizes_company_name():
    from app.modules.external_query.dtos.external_query import WorkspaceExternalContextOut

    ctx = WorkspaceExternalContextOut(
        workspace_id=uuid.uuid4(),
        application_id=uuid.uuid4(),
        company_id=uuid.uuid4(),
        company_name="Công ty Cổ phần Đông Hải Bến Tre (Dohaco)",
        tax_code="1300358260",
    )

    # Khớp MST, chỉ khác phần tên viết tắt trong ngoặc -> không cảnh báo
    mismatch, msg = ExternalQueryService._cic_identity_check(
        "1300358260",
        ctx,
        {"tax_code": "1300358260", "company_name": "Công ty Cổ phần Đông Hải Bến Tre"},
    )
    assert mismatch is False
    assert msg is None

    # Khớp MST, viết tắt CTCP -> không cảnh báo
    mismatch, msg = ExternalQueryService._cic_identity_check(
        "1300358260",
        ctx,
        {"tax_code": "1300358260", "company_name": "CTCP Đông Hải Bến Tre"},
    )
    assert mismatch is False
    assert msg is None

    # Khớp MST nhưng khác hẳn tên doanh nghiệp -> vẫn cảnh báo
    mismatch, msg = ExternalQueryService._cic_identity_check(
        "1300358260",
        ctx,
        {"tax_code": "1300358260", "company_name": "Công ty TNHH Thực phẩm Sao Mai"},
    )
    assert mismatch is True
    assert msg is not None and "Tên doanh nghiệp" in msg

    # Lệch MST -> vẫn cảnh báo
    mismatch, msg = ExternalQueryService._cic_identity_check(
        "0309876543",
        ctx,
        {"tax_code": "0309876543", "company_name": "Công ty Cổ phần Đông Hải Bến Tre"},
    )
    assert mismatch is True
    assert msg is not None and "Mã số thuế" in msg
