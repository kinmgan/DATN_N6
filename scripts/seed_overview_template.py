"""Nạp template Tổng quan mẫu (theo tờ trình tín dụng) vào PostgreSQL.

Idempotent: nếu đã có template cùng tên thì bỏ qua. Template mới chỉ được kích hoạt khi
hiện chưa có template nào active (không ghi đè lựa chọn của admin).

Cách chạy:
  - Tự động khi chạy `make seed` (được gọi từ `scripts/seed.py`).
  - Hoặc riêng: `cd backend && .venv/Scripts/python.exe ../scripts/seed_overview_template.py`
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from sqlalchemy import select  # noqa: E402

from app.core.enums import UserRole  # noqa: E402
from app.infrastructure.database import dispose_engine, session_scope  # noqa: E402
from app.modules import registry  # noqa: E402, F401
from app.modules.identity.models import User  # noqa: E402
from app.modules.overview.models import OverviewTemplate, OverviewTemplateSection  # noqa: E402

TEMPLATE_NAME = "Tổng quan hồ sơ tín dụng (mẫu)"
TEMPLATE_DESC = "Template mẫu mô phỏng tờ trình tín dụng: khách hàng, phương án vay, thu nhập, TSBĐ, CIC, điểm cần lưu ý."

# (title, width, style, icon, prompt)
SECTIONS: list[tuple[str, str, str, str, str]] = [
    (
        "Thông tin khách hàng", "HALF", "DEFAULT", "user",
        "Tóm tắt thông tin khách hàng vay: họ tên, năm sinh, giấy tờ tùy thân, địa chỉ, nghề nghiệp, "
        "nơi công tác. Trình bày dạng danh sách. Nếu thiếu thông tin nào, ghi rõ \"Không tìm thấy thông tin trong hồ sơ\".",
    ),
    (
        "Phương án vay", "HALF", "HIGHLIGHT", "wallet",
        "Khách hàng đề nghị vay bao nhiêu, mục đích sử dụng vốn, thời hạn, lãi suất và phương thức trả nợ? "
        "Nếu thiếu thông tin nào, ghi rõ \"Không tìm thấy thông tin trong hồ sơ\".",
    ),
    (
        "Nguồn thu nhập và khả năng trả nợ", "FULL", "DEFAULT", "trending-up",
        "Tóm tắt các nguồn thu nhập của khách hàng và chi phí hằng tháng. Trình bày bảng: nguồn thu, "
        "số tiền/tháng, tài liệu chứng minh. Nếu thiếu thông tin, ghi rõ \"Không tìm thấy thông tin trong hồ sơ\".",
    ),
    (
        "Tài sản bảo đảm", "FULL", "DEFAULT", "home",
        "Liệt kê tài sản bảo đảm: loại tài sản, chủ sở hữu, giấy tờ pháp lý, giá trị định giá. Trình bày dạng bảng. "
        "Nếu thiếu thông tin, ghi rõ \"Không tìm thấy thông tin trong hồ sơ\".",
    ),
    (
        "Lịch sử tín dụng", "HALF", "DEFAULT", "history",
        "Tóm tắt thông tin quan hệ tín dụng của khách hàng (CIC): dư nợ hiện tại tại các tổ chức tín dụng, "
        "nhóm nợ, lịch sử quá hạn nếu có. Nếu thiếu thông tin, ghi rõ \"Không tìm thấy thông tin trong hồ sơ\".",
    ),
    (
        "Điểm cần lưu ý", "HALF", "WARNING", "alert",
        "Có thông tin nào không nhất quán giữa các tài liệu, thiếu giấy tờ, hoặc dấu hiệu rủi ro cần chuyên viên "
        "kiểm tra thêm không? Chỉ nêu các điểm có căn cứ.",
    ),
]


async def seed_overview_template() -> None:
    async with session_scope() as s:
        if await s.scalar(select(OverviewTemplate).where(OverviewTemplate.name == TEMPLATE_NAME)):
            print("✓ Template Tổng quan mẫu đã tồn tại, bỏ qua")
            return
        has_active = await s.scalar(select(OverviewTemplate.template_id).where(OverviewTemplate.is_active))
        admin_id = await s.scalar(select(User.user_id).where(User.role == UserRole.ADMIN).order_by(User.created_at))
        tpl = OverviewTemplate(
            name=TEMPLATE_NAME, description=TEMPLATE_DESC, is_active=has_active is None, created_by=admin_id
        )
        s.add(tpl)
        await s.flush()
        for pos, (title, width, style, icon, prompt) in enumerate(SECTIONS):
            s.add(
                OverviewTemplateSection(
                    template_id=tpl.template_id, position=pos, title=title, prompt=prompt,
                    width=width, style=style, icon=icon,
                )
            )
    state = "đã kích hoạt" if has_active is None else "chưa kích hoạt (đã có template active khác)"
    print(f"✓ Đã nạp template Tổng quan mẫu ({len(SECTIONS)} section), {state}")


async def main() -> None:
    try:
        await seed_overview_template()
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
