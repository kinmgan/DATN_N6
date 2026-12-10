"""Chuẩn hóa giá trị theo kiểu field, so khớp số với đoạn trích và helper nguồn SYSTEM (mục 2.6a, 2.6b)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.modules.appraisal.services.system_sources import cic_single, list_cell, t24_single
from app.modules.appraisal.services.value_normalizer import is_deduction_field, matches_source, normalize


@pytest.mark.parametrize(
    ("data_type", "raw", "number", "text"),
    [
        ("MONEY", "16288678181", Decimal("16288678181"), None),
        ("MONEY", "-1234000000", Decimal("-1234000000"), None),
        ("MONEY", "1500.00", Decimal("1500"), None),
        ("PERCENT", "12.5", Decimal("12.5"), None),
        ("PERCENT", "12.5%", Decimal("12.5"), None),
        ("NUMBER", "3.2", Decimal("3.2"), None),
        ("DATE", "2025-12-31", None, "2025-12-31"),
        ("BOOLEAN", "True", None, "true"),
        ("CHOICE", "đầy đủ", None, "Đầy đủ"),
        ("TEXT", "  Công ty A  ", None, "Công ty A"),
    ],
)
def test_normalize_valid_values(data_type, raw, number, text):
    result = normalize(data_type, raw, ["Đầy đủ", "Thiếu"])
    assert result.error is False
    assert result.value_number == number
    assert result.value_text == text


@pytest.mark.parametrize(
    ("data_type", "raw"),
    [
        ("MONEY", "16 tỷ"),
        ("MONEY", "16.288.678.181"),
        ("MONEY", "1.000"),  # có thể là một nghìn: không đoán
        ("MONEY", "12.5"),
        ("PERCENT", "12,5"),
        ("NUMBER", "ba"),
        ("DATE", "31/12/2025"),
        ("DATE", "2025-02-30"),
        ("BOOLEAN", "có"),
        ("CHOICE", "Khác"),
    ],
)
def test_normalize_rejects_wrong_type_without_guessing(data_type, raw):
    result = normalize(data_type, raw, ["Đầy đủ"])
    assert result.error is True
    assert result.value_number is None and result.value_text is None


@pytest.mark.parametrize("raw", ["", None, "null", "None"])
def test_normalize_not_found_is_empty_without_error(raw):
    result = normalize("MONEY", raw)
    assert result == normalize("TEXT", "")


@pytest.mark.parametrize(
    "snippet",
    [
        "Doanh thu thuần 16.288.678.181",
        "Doanh thu thuần: 16,288,678,181 VND",
        "Doanh thu thuần (triệu đồng) 16.289",
        "Doanh thu thuần (triệu đồng) 16.288,68",
        "Doanh thu đạt 16,3 tỷ đồng, tức 16,29 tỷ",
        "Doanh thu thuần (nghìn đồng) | 16.288.678 |",
    ],
)
def test_money_matches_common_notations(snippet):
    assert matches_source(Decimal("16288678181"), [snippet], "MONEY") is True


@pytest.mark.parametrize(
    "snippet",
    [
        "Doanh thu thuần 16.288.678.180",  # cùng đơn vị đồng thì phải đúng từng đồng
        "Doanh thu thuần 15.100.000.000",
        "Ngày 16 tháng 5",  # số quá ngắn không được coi là 16 tỷ
        "",
    ],
)
def test_money_does_not_match_other_numbers(snippet):
    assert matches_source(Decimal("16288678181"), [snippet], "MONEY") is False


def test_negative_numbers_require_negative_notation():
    assert matches_source(Decimal("-1234"), ["Lỗ (1.234)"], "MONEY") is True
    assert matches_source(Decimal("-1234"), ["Lỗ -1.234"], "MONEY") is True
    assert matches_source(Decimal("-1234"), ["Lãi 1.234"], "MONEY") is False
    assert matches_source(Decimal("1234"), ["Lỗ (1.234)"], "MONEY") is False


def test_percent_allows_rounding_but_not_scaling():
    assert matches_source(Decimal("12.5"), ["tăng 12,5%"], "PERCENT") is True
    assert matches_source(Decimal("12.46"), ["tăng 12,5%"], "PERCENT") is True
    assert matches_source(Decimal("12.5"), ["12500 đồng"], "PERCENT") is False


def test_no_snippet_never_matches():
    assert matches_source(Decimal("1"), [], "NUMBER") is False


def test_cic_total_debt_prefers_total_then_sums_balances():
    debts = [{"balance": "140000000000.00"}, {"balance": 5}]
    assert cic_single({"total_outstanding_debt_vnd": "7.00", "debts": debts}, "cic.total_debt") == "7"
    assert cic_single({"debts": debts}, "cic.total_debt") == "140000000005"
    assert cic_single({}, "cic.total_debt") == ""
    assert cic_single({"credit_score": 785}, "cic.credit_score") == "785"


def test_t24_turnover_uses_transactions_of_last_12_months():
    accounts = [
        {
            "balance": "100.00",
            "transactions": [
                {"date": "2026-11-01", "amount": "10", "direction": "CREDIT"},
                {"date": "2024-01-01", "amount": "99", "direction": "CREDIT"},
                {"date": "2026-06-01", "amount": "4", "direction": "DEBIT"},
            ],
        }
    ]
    as_of = date(2026, 12, 1)
    assert t24_single(accounts, "t24.total_balance", as_of) == "100"
    assert t24_single(accounts, "t24.total_credit_12m", as_of) == "10"
    assert t24_single(accounts, "t24.total_debit_12m", as_of) == "4"
    assert list_cell({"balance": "100.00"}, "t24.accounts.balance") == "100"
    assert list_cell({"maturity_to": "2027-01-01"}, "cic.debts.maturity_to") == "2027-01-01"


def test_deduction_fields_match_bracketed_source_numbers():
    snippet = "| 4. Giá vốn hàng bán | (3.043.637.017.374) |"
    number = Decimal("3043637017374")
    assert matches_source(number, [snippet], "MONEY", deduction=True) is True
    assert matches_source(number, [snippet], "MONEY") is False
    # Dấu trừ viết rõ vẫn là số âm
    assert matches_source(Decimal("1234"), ["Chi phí -1.234"], "MONEY", deduction=True) is False


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("gia_von_hang_ban", True),
        ("chi_phi_lai_vay", True),
        ("loi_nhuan_sau_thue", False),
        ("doanh_thu_thuan", False),
    ],
)
def test_is_deduction_field(code, expected):
    assert is_deduction_field(code) is expected
