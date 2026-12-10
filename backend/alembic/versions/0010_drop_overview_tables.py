"""Gỡ trang Tổng quan: xóa 3 bảng overview_* (thay bằng appraisal_*, migration 0009).

Dữ liệu Overview không được chuyển sang trang thẩm định. Downgrade chỉ tạo lại bảng rỗng.

Revision ID: 0010
Revises: 0009
"""

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP TABLE IF EXISTS workspace_overview_sections")
    op.execute("DROP TABLE IF EXISTS overview_template_sections")  # kéo theo trigger của bảng
    op.execute("DROP TABLE IF EXISTS overview_templates")


def downgrade() -> None:
    op.execute(
        """
        CREATE TABLE overview_templates (
            template_id  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            name         VARCHAR(200) NOT NULL,
            description  TEXT,
            is_active    BOOLEAN      NOT NULL DEFAULT FALSE,
            created_by   UUID         REFERENCES users (user_id),
            created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at   TIMESTAMPTZ  NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_overview_templates_active ON overview_templates (is_active) WHERE is_active"
    )
    op.execute(
        """
        CREATE TABLE overview_template_sections (
            section_id   UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            template_id  UUID         NOT NULL REFERENCES overview_templates (template_id) ON DELETE CASCADE,
            position     INTEGER      NOT NULL,
            title        VARCHAR(200) NOT NULL,
            prompt       TEXT         NOT NULL,
            width        VARCHAR(10)  NOT NULL DEFAULT 'FULL',
            style        VARCHAR(20)  NOT NULL DEFAULT 'DEFAULT',
            icon         VARCHAR(50),
            is_active    BOOLEAN      NOT NULL DEFAULT TRUE,
            created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
            CONSTRAINT ck_ots_position CHECK (position >= 0),
            CONSTRAINT ck_ots_width CHECK (width IN ('FULL', 'HALF')),
            CONSTRAINT ck_ots_style CHECK (style IN ('DEFAULT', 'HIGHLIGHT', 'WARNING'))
        )
        """
    )
    op.execute("CREATE INDEX idx_ots_template ON overview_template_sections (template_id, position)")
    op.execute(
        """
        CREATE TABLE workspace_overview_sections (
            id                 UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            workspace_id       UUID        NOT NULL REFERENCES workspaces (workspace_id) ON DELETE CASCADE,
            section_id         UUID        NOT NULL REFERENCES overview_template_sections (section_id),
            turn_id            UUID        NOT NULL UNIQUE REFERENCES interaction_turns (turn_id) ON DELETE CASCADE,
            source_fingerprint VARCHAR(64),
            created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX idx_wos_ws_section ON workspace_overview_sections "
        "(workspace_id, section_id, created_at DESC)"
    )
    for table in ("overview_templates", "overview_template_sections"):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_updated_at
            BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION set_updated_at()
            """
        )
