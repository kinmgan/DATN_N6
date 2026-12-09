"""Phiên bản hóa chunk khi xử lý lại tài liệu (OCR Hub mục 7.4).

- `document_contents.processing_version`: số lần xử lý (OCR + chunk + embed) đã hoàn tất; 0 = chưa xử lý.
- `document_chunks.processing_version`: chunk thuộc lần xử lý nào.
- `document_chunks.superseded_at`: thời điểm bị bản mới thay thế; NULL = chunk hiện hành.
  Ingest lại không xóa chunk cũ (có thể đang được trích dẫn), chỉ đánh dấu; tìm kiếm chỉ dùng chunk hiện hành.

Revision ID: 0007
Revises: 0006
"""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE document_contents ADD COLUMN processing_version INTEGER NOT NULL DEFAULT 0")
    op.execute(
        "ALTER TABLE document_contents ADD CONSTRAINT ck_document_contents_processing_version "
        "CHECK (processing_version >= 0)"
    )
    # Tài liệu đã có chunk coi như đã xử lý một lần.
    op.execute(
        "UPDATE document_contents c SET processing_version = 1 "
        "WHERE EXISTS (SELECT 1 FROM document_chunks k WHERE k.content_id = c.content_id)"
    )
    op.execute("ALTER TABLE document_chunks ADD COLUMN processing_version INTEGER NOT NULL DEFAULT 1")
    op.execute(
        "ALTER TABLE document_chunks ADD CONSTRAINT ck_document_chunks_processing_version "
        "CHECK (processing_version > 0)"
    )
    op.execute("ALTER TABLE document_chunks ADD COLUMN superseded_at TIMESTAMPTZ")
    op.execute(
        "CREATE INDEX idx_chunks_current ON document_chunks (content_id, page_number, paragraph_index) "
        "WHERE superseded_at IS NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_chunks_current")
    op.execute("ALTER TABLE document_chunks DROP COLUMN IF EXISTS superseded_at")
    op.execute("ALTER TABLE document_chunks DROP CONSTRAINT IF EXISTS ck_document_chunks_processing_version")
    op.execute("ALTER TABLE document_chunks DROP COLUMN IF EXISTS processing_version")
    op.execute("ALTER TABLE document_contents DROP CONSTRAINT IF EXISTS ck_document_contents_processing_version")
    op.execute("ALTER TABLE document_contents DROP COLUMN IF EXISTS processing_version")
