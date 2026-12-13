"""TC_QD_006/007: MST tra cứu CIC phải đúng định dạng 10 hoặc 13 chữ số."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.modules.external_query.dtos.external_query import CicDirectQueryRequest


@pytest.mark.parametrize("value", ["abc", "123", "12345678901234567890", "' OR 1=1--", "<script>alert(1)</script>", "01012345a7"])
def test_invalid_tax_code_rejected(value):
    with pytest.raises(ValidationError):
        CicDirectQueryRequest(tax_code=value)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("0101234567", "0101234567"), (" 0101234567 ", "0101234567"), ("0101234567-001", "0101234567-001"), ("", None), ("   ", None), (None, None)],
)
def test_valid_or_empty_tax_code(value, expected):
    assert CicDirectQueryRequest(tax_code=value).tax_code == expected
