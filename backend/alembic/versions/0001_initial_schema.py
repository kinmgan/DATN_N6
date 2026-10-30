"""Schema ban đầu = đúng file schema.sql của tài liệu N6 (extension vector + enum + 20 bảng).

Nguồn gốc: alembic/sql/0001_schema.sql (bản sao docs/schema.sql). Các model SQLAlchemy ánh xạ 1-1 với schema này.
Muốn đổi schema: viết migration MỚI (make migration m="..."), đừng sửa file này sau khi đã deploy.

Revision ID: 0001
Revises:
"""

import re
from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

_SQL = Path(__file__).resolve().parent.parent / "sql" / "0001_schema.sql"

_TABLES_DROP_ORDER = [
    "feedbacks", "bookmarks", "citation_references", "document_chunks", "external_query_records",
    "external_source_systems", "citations", "evidences", "interaction_turns", "conversation_threads",
    "investigation_runs", "knowledge_document_versions", "knowledge_documents", "knowledge_categories",
    "source_documents", "document_contents", "workspace_assignments", "workspaces", "credit_applications",
    "companies", "users",
]
_ENUMS = [
    "workspace_status", "application_status", "rating_enum", "turn_status", "document_processing_status",
    "user_role", "assignment_status", "source_system_status", "run_status", "termination_reason",
    "feedback_reason_enum",
]


def _statements(sql: str) -> list[str]:
    sql = re.sub(r"--[^\n]*", "", sql)  # bỏ comment (file không có ';' hay '--' trong chuỗi)
    out = []
    for stmt in sql.split(";"):
        s = stmt.strip()
        if s and s.upper() not in {"BEGIN", "COMMIT"}:  # Alembic tự quản lý transaction
            out.append(s)
    return out


def upgrade() -> None:
    for stmt in _statements(_SQL.read_text(encoding="utf-8")):
        op.execute(stmt)


def downgrade() -> None:
    for t in _TABLES_DROP_ORDER:
        op.execute(f"DROP TABLE IF EXISTS {t} CASCADE")
    for e in _ENUMS:
        op.execute(f"DROP TYPE IF EXISTS {e}")
    op.execute("DROP EXTENSION IF EXISTS vector")
