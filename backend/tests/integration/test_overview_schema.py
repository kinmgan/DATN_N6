"""Kiểm tra bảng/ràng buộc của migration 0005 (trang Tổng quan hồ sơ)."""

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.overview.models import OverviewTemplate, OverviewTemplateSection

pytestmark = pytest.mark.integration


async def test_only_one_active_template(session):
    session.add(OverviewTemplate(name="A", is_active=True))
    await session.flush()
    session.add(OverviewTemplate(name="B", is_active=False))
    session.add(OverviewTemplate(name="C", is_active=False))
    await session.flush()  # nhiều template không active là hợp lệ
    session.add(OverviewTemplate(name="D", is_active=True))
    with pytest.raises(IntegrityError):
        await session.flush()


async def test_section_defaults_and_checks(session):
    tpl = OverviewTemplate(name="T")
    session.add(tpl)
    await session.flush()
    sec = OverviewTemplateSection(template_id=tpl.template_id, position=0, title="t", prompt="p")
    session.add(sec)
    await session.flush()
    await session.refresh(sec)
    assert (sec.width, sec.style, sec.is_active) == ("FULL", "DEFAULT", True)
    assert tpl.is_active is False
    session.add(OverviewTemplateSection(template_id=tpl.template_id, position=1, title="x", prompt="p", width="BAD"))
    with pytest.raises(IntegrityError):
        await session.flush()
