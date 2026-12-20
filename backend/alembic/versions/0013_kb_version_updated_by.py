"""Thêm cột `updated_by` (UUID nullable, FK users.user_id) vào bảng `knowledge_document_versions`.

Ghi nhận quản trị viên đã publish/cập nhật phiên bản tài liệu Kho tri thức (KB)
để phục vụ kiểm toán (Audit Log). Dữ liệu cũ giữ NULL (hệ thống / seed).

Revision ID: 0013
Revises: 0012
"""

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE knowledge_document_versions
        ADD COLUMN updated_by UUID REFERENCES users(user_id) ON DELETE SET NULL
        """
    )
    op.execute(
        """
        CREATE INDEX idx_kdv_updated_by
        ON knowledge_document_versions (updated_by)
        WHERE updated_by IS NOT NULL
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_kdv_updated_by")
    op.execute("ALTER TABLE knowledge_document_versions DROP COLUMN IF EXISTS updated_by")
