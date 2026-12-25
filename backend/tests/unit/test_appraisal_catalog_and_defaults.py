"""Unit test cho catalog (source_key, formula_key, data_type), dữ liệu mặc định Phụ lục A và DTO."""

from __future__ import annotations

import re

import pytest
from pydantic import ValidationError

from app.modules.appraisal.catalog import (
    COMMENTARY_FIELD_CODE,
    DATA_TYPES,
    FORMULA_DATA_TYPES,
    FORMULA_KEYS,
    FORMULA_KEYS_BY_KEY,
    SOURCE_KEYS,
    SOURCE_KEYS_BY_KEY,
)
from app.modules.appraisal.defaults import DEFAULT_PAGES
from app.modules.appraisal.dtos.appraisal_admin import FieldCreate, PageCreate, SectionCreate, TemplateCreate
from app.modules.appraisal.enums import (
    FIELD_CODE_PATTERN,
    AppraisalDataType,
    AppraisalLayout,
    AppraisalShowCondition,
    AppraisalSourceType,
)
from app.modules.appraisal.services.template_service import get_catalog

_CODE_RE = re.compile(FIELD_CODE_PATTERN)


def test_catalog_integrity():
    assert len(SOURCE_KEYS) == len(SOURCE_KEYS_BY_KEY) == 28
    assert len(FORMULA_KEYS) == len(FORMULA_KEYS_BY_KEY) == 21
    assert {d.key for d in DATA_TYPES} == set(AppraisalDataType)

    for s in SOURCE_KEYS:
        assert s.group in {"LOS", "CIC", "T24"}
        assert s.layout in {AppraisalLayout.SINGLE, AppraisalLayout.LIST}
        if s.layout == AppraisalLayout.LIST:
            assert s.list_root is not None and s.key.startswith(f"{s.list_root}.")
        else:
            assert s.list_root is None

    for f in FORMULA_KEYS:
        assert f.data_type in FORMULA_DATA_TYPES
        assert len(f.source_field_codes) >= 1
        for code in f.source_field_codes:
            assert _CODE_RE.match(code), code

    catalog = get_catalog()
    assert len(catalog.source_keys) == 28
    assert len(catalog.formula_keys) == 21
    assert len(catalog.data_types) == len(AppraisalDataType)


def test_default_template_matches_appendix_a():
    assert len(DEFAULT_PAGES) == 7
    sections = [s for p in DEFAULT_PAGES for s in p.sections]
    assert len(sections) == 26

    # Trang Tài sản bảo đảm có điều kiện HAS_COLLATERAL
    collateral_pages = [p for p in DEFAULT_PAGES if p.show_condition == AppraisalShowCondition.HAS_COLLATERAL]
    assert [p.title for p in collateral_pages] == ["Tài sản bảo đảm"]

    # Đếm section chạy lượt điều tra: có ít nhất 1 field EXTRACT hoặc có instruction
    def _needs_turn(sec) -> bool:
        return bool(sec.instruction) or any(f.source_type == AppraisalSourceType.EXTRACT for f in sec.fields)

    no_turn = [s.title for s in sections if not _needs_turn(s)]
    assert no_turn == ["Thông tin doanh nghiệp (LOS)", "Dư nợ tại các TCTD", "Hệ số", "Đối chiếu chéo"]
    assert sum(1 for s in sections if _needs_turn(s)) == 22

    all_field_codes: set[str] = set()
    for p in DEFAULT_PAGES:
        for sec in p.sections:
            codes_in_sec: set[str] = set()
            list_roots: set[str] = set()
            for f in sec.fields:
                assert _CODE_RE.match(f.code), f.code
                assert f.code != COMMENTARY_FIELD_CODE
                assert f.code not in codes_in_sec, (sec.title, f.code)
                codes_in_sec.add(f.code)
                all_field_codes.add(f.code)

                if f.source_type == AppraisalSourceType.SYSTEM:
                    assert f.source_key in SOURCE_KEYS_BY_KEY
                    spec = SOURCE_KEYS_BY_KEY[f.source_key]
                    assert spec.layout == sec.layout
                    if sec.layout == AppraisalLayout.LIST:
                        assert spec.list_root is not None
                        list_roots.add(spec.list_root)
                elif f.source_type == AppraisalSourceType.FORMULA:
                    assert f.formula_key in FORMULA_KEYS_BY_KEY
                    assert f.data_type in FORMULA_DATA_TYPES
                else:
                    assert f.source_type == AppraisalSourceType.EXTRACT
                    assert f.source_key is None and f.formula_key is None

                if f.data_type == AppraisalDataType.CHOICE:
                    assert f.options and len(f.options) == len(set(f.options))
                else:
                    assert f.options is None
            assert len(list_roots) <= 1, (sec.title, list_roots)

    # Mọi mã field gốc được FORMULA_KEYS tham chiếu đều tồn tại trong bộ mặc định
    for formula in FORMULA_KEYS:
        for req_code in formula.source_field_codes:
            assert req_code in all_field_codes, (formula.key, req_code)


def test_admin_dto_validation():
    with pytest.raises(ValidationError):
        TemplateCreate(name="   ")
    with pytest.raises(ValidationError):
        TemplateCreate(name="x" * 201)
    with pytest.raises(ValidationError):
        PageCreate(title="", show_condition=None)
    with pytest.raises(ValidationError):
        PageCreate(title="T", show_condition="UNKNOWN")
    with pytest.raises(ValidationError):
        SectionCreate(title="S", layout="GRID")
    with pytest.raises(ValidationError):
        FieldCreate(code="DoanhThu", name="DT", source_type="EXTRACT", data_type="MONEY")
    with pytest.raises(ValidationError):
        FieldCreate(code="1_abc", name="A", source_type="EXTRACT", data_type="TEXT")
    with pytest.raises(ValidationError):
        FieldCreate(code="a_b", name="   ", source_type="EXTRACT", data_type="TEXT")

