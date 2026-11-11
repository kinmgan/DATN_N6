"""Bổ sung giá trị enum cho TurnStatus và TerminationReason (Tuần 7).

- turn_status: thêm 'CANCELED' (hỗ trợ chuyên viên chủ động dừng/hủy lượt hỏi đáp).
- termination_reason: thêm 'ANSWERED_FROM_CONTEXT' (biểu diễn trường hợp dừng ở Bước 0 từ ngữ cảnh).

Revision ID: 0003
Revises: 0002
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE turn_status ADD VALUE IF NOT EXISTS 'CANCELED'")
    op.execute("ALTER TYPE termination_reason ADD VALUE IF NOT EXISTS 'ANSWERED_FROM_CONTEXT'")


def downgrade() -> None:
    # PostgreSQL không hỗ trợ xoá trực tiếp một giá trị khỏi ENUM bằng ALTER TYPE ... DROP VALUE.
    pass

