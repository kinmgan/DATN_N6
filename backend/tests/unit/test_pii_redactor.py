"""Unit & integration tests cho `app.core.pii_redactor`, logging filter và Langfuse telemetry."""

from __future__ import annotations

import io
import json
import logging
from typing import Any

import pytest

from app.core.logging import JsonFormatter, _PiiRedactionFilter, _RequestIdFilter, _SafeTextFormatter
from app.core.pii_redactor import REDACTED_JWT, REDACTED_SECRET, redact_text, redact_value
from app.infrastructure.observability.telemetry import Telemetry

# ---------------------------------------------------------------------------
# 1. Positive tests: redact_text (chuỗi văn bản tự do)
# ---------------------------------------------------------------------------


def test_redact_text_jwt_and_inline_secrets() -> None:
    fake_jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ1c2VyLTEyMyJ9.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    text = f"Authorization: Bearer {fake_jwt} | raw={fake_jwt} | password=MySecret123 api_key=sk-live-999999"
    redacted = redact_text(text)

    assert fake_jwt not in redacted
    assert "MySecret123" not in redacted
    assert "sk-live-999999" not in redacted
    assert REDACTED_JWT in redacted
    assert f"password={REDACTED_SECRET}" in redacted
    assert f"api_key={REDACTED_SECRET}" in redacted


def test_redact_text_email_and_vn_phone() -> None:
    text = "Liên hệ nguyen.van.an@thephoabinh.vn hoặc SĐT 0912345678 / +84 987 654 321 / 038-123-4567."
    redacted = redact_text(text)

    assert "nguyen.van.an@thephoabinh.vn" not in redacted
    assert "n***@thephoabinh.vn" in redacted
    assert "0912345678" not in redacted
    assert "091****678" in redacted
    assert "987 654 321" not in redacted
    assert "+84****321" in redacted
    assert "038-123-4567" not in redacted
    assert "038****567" in redacted


def test_redact_text_cccd_with_and_without_context() -> None:
    text = (
        "Người đại diện: Nguyễn Văn An, CCCD: 001092001234, CMND cũ 012345678. "
        "Cổ đông phụ có số 079195009876."
    )
    redacted = redact_text(text)

    assert "001092001234" not in redacted
    assert "[CCCD:****1234]" in redacted
    assert "012345678" not in redacted
    assert "[CCCD:****5678]" in redacted
    assert "079195009876" not in redacted
    assert "[CCCD:****9876]" in redacted


def test_redact_text_bank_account_with_context() -> None:
    text = "Tài khoản giải ngân STK: 0071000001001 và số tài khoản 19034567890123."
    redacted = redact_text(text)

    assert "0071000001001" not in redacted
    assert "*********1001" in redacted
    assert "19034567890123" not in redacted
    assert "**********0123" in redacted


# ---------------------------------------------------------------------------
# 2. Negative / Anti-False-Positive tests (dữ liệu tài chính BCTC, MST, ngày)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "financial_text",
    [
        "Vốn điều lệ: 250000000000.00 VND, hạn mức đề nghị 80000000000.00 VND.",
        "Doanh thu thuần 12 tháng: 1,250,000,000,000 đồng; số dư 42.500.000.000 VNĐ.",
        "Công ty Cổ phần Đông Hải Bến Tre, MST: 1300358260, thành lập ngày 15/03/2012.",
        "Kỳ báo cáo: 2025-12-31; D/E = 1.85; ROE = 42.3%; DSCR = 2.15x.",
        "Mã số thuế 0101234567 (10 chữ số, không phải SĐT đầu 03/05/07/08/09).",
    ],
)
def test_redact_text_preserves_financial_numbers_and_tax_codes(financial_text: str) -> None:
    assert redact_text(financial_text) == financial_text


def test_redact_value_seed_t24_and_los_payload() -> None:
    payload = {
        "cif_code": "CIF-DHC-002",
        "tax_code": "1300358260",
        "company_name": "Công ty Cổ phần Đông Hải Bến Tre",
        "account_no": "0071000002002",
        "balance": "42500000000.00",
        "credit_turnover_12m": 1250000000000,
        "legal_representative": {
            "name": "Nguyễn Văn An",
            "cccd": "001092001234",
            "phone": "0912345678",
            "email": "an.nv@dhc.vn",
        },
        "auth": {
            "password": "super-secret-password",
            "api_key": "sk-or-v1-secret",
            "access_token": "tok-abc",
        },
        # Đảm bảo các trường đếm token LLM của Langfuse KHÔNG bị coi là secret
        "usage": {
            "prompt_tokens": 1200,
            "completion_tokens": 450,
            "total_tokens": 1650,
            "max_tokens": 2048,
        },
    }

    redacted = redact_value(payload)

    # Giữ nguyên nghiệp vụ tài chính & định danh doanh nghiệp
    assert redacted["cif_code"] == "CIF-DHC-002"
    assert redacted["tax_code"] == "1300358260"
    assert redacted["company_name"] == "Công ty Cổ phần Đông Hải Bến Tre"
    assert redacted["balance"] == "42500000000.00"
    assert redacted["credit_turnover_12m"] == 1250000000000
    assert redacted["usage"] == {
        "prompt_tokens": 1200,
        "completion_tokens": 450,
        "total_tokens": 1650,
        "max_tokens": 2048,
    }

    # Che giấu đúng PII & secrets
    assert redacted["account_no"] == "*********2002"
    assert redacted["legal_representative"]["name"] == "Nguyễn Văn An"
    assert redacted["legal_representative"]["cccd"] == "[CCCD:****1234]"
    assert redacted["legal_representative"]["phone"] == "091****678"
    assert redacted["legal_representative"]["email"] == "a***@dhc.vn"
    assert redacted["auth"] == {
        "password": REDACTED_SECRET,
        "api_key": REDACTED_SECRET,
        "access_token": REDACTED_SECRET,
    }


# ---------------------------------------------------------------------------
# 3. Integration tests: Application Logger (Text & JSON & Exception)
# ---------------------------------------------------------------------------


def _build_test_logger(name: str, *, json_logs: bool) -> tuple[logging.Logger, io.StringIO]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.addFilter(_RequestIdFilter())
    handler.addFilter(_PiiRedactionFilter())
    handler.setFormatter(
        JsonFormatter()
        if json_logs
        else _SafeTextFormatter("%(levelname)s [%(request_id)s] %(name)s: %(message)s")
    )
    test_logger = logging.getLogger(name)
    test_logger.handlers = [handler]
    test_logger.setLevel(logging.INFO)
    test_logger.propagate = False
    return test_logger, stream


def test_logging_filter_redacts_text_and_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.core.logging.is_redaction_enabled", lambda: True)
    test_logger, stream = _build_test_logger("test.pii.text", json_logs=False)

    test_logger.info("Tra cứu STK: %s cho CCCD %s", "0071000001001", "001092001234")
    try:
        raise RuntimeError("Upstream failed with password=TopSecret99 and email=admin@bank.vn")
    except RuntimeError:
        test_logger.exception("External call failed")

    output = stream.getvalue()
    assert "0071000001001" not in output
    assert "*********1001" in output
    assert "001092001234" not in output
    assert "[CCCD:****1234]" in output
    assert "TopSecret99" not in output
    assert f"password={REDACTED_SECRET}" in output
    assert "admin@bank.vn" not in output
    assert "a***@bank.vn" in output


def test_logging_filter_redacts_json_extra_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.core.logging.is_redaction_enabled", lambda: True)
    test_logger, stream = _build_test_logger("test.pii.json", json_logs=True)

    test_logger.info(
        "t24_query_done",
        extra={"account_no": "0071000002002", "tax_code": "1300358260", "api_key": "secret-123"},
    )
    record = json.loads(stream.getvalue().strip())

    assert record["account_no"] == "*********2002"
    assert record["tax_code"] == "1300358260"
    assert record["api_key"] == REDACTED_SECRET


def test_logging_filter_can_be_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.core.logging.is_redaction_enabled", lambda: False)
    test_logger, stream = _build_test_logger("test.pii.disabled", json_logs=False)

    test_logger.info("STK: 0071000001001")
    assert "0071000001001" in stream.getvalue()


# ---------------------------------------------------------------------------
# 4. Integration tests: Langfuse Telemetry Wrapper
# ---------------------------------------------------------------------------


class _FakeLangfuseHandle:
    def __init__(self, kind: str, calls: list[tuple[str, dict[str, Any]]], *, id: str = "id-1") -> None:
        self.kind = kind
        self.calls = calls
        self.id = id

    def span(self, **kwargs: Any) -> _FakeLangfuseHandle:
        self.calls.append(("span", kwargs))
        return _FakeLangfuseHandle("span", self.calls, id="span-1")

    def generation(self, **kwargs: Any) -> _FakeLangfuseHandle:
        self.calls.append(("generation", kwargs))
        return _FakeLangfuseHandle("generation", self.calls, id="gen-1")

    def update(self, **kwargs: Any) -> None:
        self.calls.append((f"{self.kind}.update", kwargs))

    def end(self, **kwargs: Any) -> None:
        self.calls.append((f"{self.kind}.end", kwargs))


class _FakeLangfuseClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def trace(self, **kwargs: Any) -> _FakeLangfuseHandle:
        self.calls.append(("trace", kwargs))
        return _FakeLangfuseHandle("trace", self.calls, id=str(kwargs.get("id", "trace-1")))

    def score(self, **kwargs: Any) -> None:
        self.calls.append(("score", kwargs))


def _make_telemetry_with_fake_client(fake_client: _FakeLangfuseClient) -> Telemetry:
    telemetry = object.__new__(Telemetry)
    telemetry.enabled = True
    telemetry._client = fake_client
    return telemetry


def test_telemetry_sanitizes_trace_span_generation_and_score(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.infrastructure.observability.telemetry.is_redaction_enabled", lambda: True)
    fake_client = _FakeLangfuseClient()
    telemetry = _make_telemetry_with_fake_client(fake_client)

    trace = telemetry.trace(
        "investigation",
        id="tr-001",
        input={"question": "Kiểm tra CCCD 001092001234", "authorization": "Bearer secret"},
        metadata={"tax_code": "1300358260"},
    )
    assert trace.id == "tr-001"

    span = trace.span(name="tool:t24", input={"account_no": "0071000002002"})
    span.end(output={"account_no": "0071000002002", "balance": "42500000000.00"})

    gen = trace.generation(
        name="llm:answer",
        input="Gọi khách hàng qua 0912345678",
        metadata={"prompt_tokens": 500, "api_key": "sk-secret"},
    )
    gen.end(output="Email khách hàng: an@company.vn")

    telemetry.score("tr-001", "feedback", 1.0, comment="Tốt, liên hệ 0912345678 để bổ sung")

    calls_by_name = dict(fake_client.calls)
    assert calls_by_name["trace"]["input"]["question"] == "Kiểm tra CCCD [CCCD:****1234]"
    assert calls_by_name["trace"]["input"]["authorization"] == REDACTED_SECRET
    assert calls_by_name["trace"]["metadata"]["tax_code"] == "1300358260"

    assert calls_by_name["span"]["input"]["account_no"] == "*********2002"
    assert calls_by_name["span.end"]["output"]["account_no"] == "*********2002"
    assert calls_by_name["span.end"]["output"]["balance"] == "42500000000.00"

    assert calls_by_name["generation"]["input"] == "Gọi khách hàng qua 091****678"
    assert calls_by_name["generation"]["metadata"]["prompt_tokens"] == 500
    assert calls_by_name["generation"]["metadata"]["api_key"] == REDACTED_SECRET
    assert calls_by_name["generation.end"]["output"] == "Email khách hàng: a***@company.vn"

    assert calls_by_name["score"]["comment"] == "Tốt, liên hệ 091****678 để bổ sung"


def test_telemetry_passthrough_when_redaction_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.infrastructure.observability.telemetry.is_redaction_enabled", lambda: False)
    fake_client = _FakeLangfuseClient()
    telemetry = _make_telemetry_with_fake_client(fake_client)

    trace = telemetry.trace("investigation", input={"account_no": "0071000002002"})
    trace.span(name="tool:t24", input={"phone": "0912345678"})
    telemetry.score("tr-001", "feedback", 1.0, comment="0912345678")

    calls_by_name = dict(fake_client.calls)
    assert calls_by_name["trace"]["input"]["account_no"] == "0071000002002"
    assert calls_by_name["span"]["input"]["phone"] == "0912345678"
    assert calls_by_name["score"]["comment"] == "0912345678"
