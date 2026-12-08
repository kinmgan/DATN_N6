"""Giá trị enum của module appraisal phải khớp CHECK trong migration 0009 (VARCHAR + CHECK, không có ENUM Postgres)."""

from __future__ import annotations

import re

import pytest

from app.modules.appraisal.enums import (
    FIELD_CODE_PATTERN,
    PERIOD_PATTERN,
    AppraisalAction,
    AppraisalActorType,
    AppraisalDataType,
    AppraisalLayout,
    AppraisalSourceType,
)
from tests.conftest import BACKEND

MIGRATION = (BACKEND / "alembic" / "versions" / "0009_appraisal_tables.py").read_text(encoding="utf-8")


def _check_values(constraint: str) -> list[str]:
    match = re.search(rf"CONSTRAINT {constraint}\s+CHECK \(\w+ IN \((.*?)\)\)", MIGRATION, re.S)
    assert match, constraint
    return re.findall(r"'([A-Z_]+)'", match.group(1))


@pytest.mark.parametrize(
    ("constraint", "enum_cls"),
    [
        ("ck_appraisal_sections_layout", AppraisalLayout),
        ("ck_appraisal_fields_source_type", AppraisalSourceType),
        ("ck_appraisal_fields_data_type", AppraisalDataType),
        ("ck_appraisal_block_events_actor_type", AppraisalActorType),
        ("ck_appraisal_block_events_action", AppraisalAction),
    ],
)
def test_enum_matches_migration_check(constraint, enum_cls):
    assert _check_values(constraint) == [m.value for m in enum_cls]


def test_patterns_match_migration():
    assert f"'{FIELD_CODE_PATTERN}'" in MIGRATION
    assert f"'{PERIOD_PATTERN}'" in MIGRATION


@pytest.mark.parametrize("period", ["2019", "2020-6T", "2020-Q2"])
def test_period_pattern_accepts(period):
    assert re.match(PERIOD_PATTERN, period)


@pytest.mark.parametrize("period", ["19", "2020-6t", "2020-Q5", "2020-H1", "2019/2020"])
def test_period_pattern_rejects(period):
    assert not re.match(PERIOD_PATTERN, period)
