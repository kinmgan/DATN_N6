"""Tóm tắt chất lượng OCR của tài liệu (OCR Hub mục 4.2).

`document_contents.ocr_summary`: điểm tin cậy, trang đã tự xoay, trang cần kiểm tra - để danh sách tài liệu
không phải đọc từng file JSON trên object storage. NULL = tài liệu xử lý trước khi có tính năng này.

Revision ID: 0008
Revises: 0007
"""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE document_contents ADD COLUMN ocr_summary JSONB")


def downgrade() -> None:
    op.execute("ALTER TABLE document_contents DROP COLUMN IF EXISTS ocr_summary")
