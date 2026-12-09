"""Trang thẩm định theo khối: 9 bảng appraisal_* (đặc tả appraisal-page-spec mục 4).

- Bảng 1-4 (template, page, section, field): sửa tại chỗ, xóa mềm bằng `deleted_at`; trigger updated_at.
- Bảng 5 (appraisal_workspace_templates): hồ sơ dùng template nào.
- Bảng 6-9 (generations, field_values, page_versions, block_events): CHỈ THÊM DÒNG. Trigger chặn
  UPDATE/DELETE (row-level) và TRUNCATE (statement-level), dùng lại `forbid_modification()` của 0002.
- VARCHAR + CHECK (không dùng ENUM Postgres) để downgrade sạch; `reasons` dùng lại `feedback_reason_enum`.
- Bảng overview_* KHÔNG xóa ở đây: xóa ở 0010 cùng lúc gỡ code Overview.

Revision ID: 0009
Revises: 0008
"""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

_MUTABLE_TABLES = ("appraisal_templates", "appraisal_pages", "appraisal_sections", "appraisal_fields")
_APPEND_ONLY_TABLES = (
    "appraisal_generations",
    "appraisal_field_values",
    "appraisal_page_versions",
    "appraisal_block_events",
)


def upgrade() -> None:
    # ---- 1-4: cấu trúc template ------------------------------------------------
    op.execute(
        """
        CREATE TABLE appraisal_templates (
            template_id  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            name         VARCHAR(200) NOT NULL,
            description  TEXT,
            is_active    BOOLEAN      NOT NULL DEFAULT FALSE,
            created_by   UUID         REFERENCES users (user_id),
            created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
            deleted_at   TIMESTAMPTZ,
            CONSTRAINT ck_appraisal_templates_active_not_deleted CHECK (NOT (is_active AND deleted_at IS NOT NULL))
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_appraisal_templates_active ON appraisal_templates (is_active) WHERE is_active"
    )
    op.execute(
        """
        CREATE TABLE appraisal_pages (
            page_id         UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            template_id     UUID         NOT NULL REFERENCES appraisal_templates (template_id) ON DELETE CASCADE,
            title           VARCHAR(200) NOT NULL,
            position        INTEGER      NOT NULL,
            show_condition  VARCHAR(30),
            created_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
            deleted_at      TIMESTAMPTZ,
            CONSTRAINT ck_appraisal_pages_position CHECK (position >= 0),
            CONSTRAINT ck_appraisal_pages_show_condition
                CHECK (show_condition IS NULL OR show_condition IN ('HAS_COLLATERAL'))
        )
        """
    )
    op.execute("CREATE INDEX idx_appraisal_pages_template ON appraisal_pages (template_id, position)")
    op.execute(
        """
        CREATE TABLE appraisal_sections (
            section_id   UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            page_id      UUID         NOT NULL REFERENCES appraisal_pages (page_id) ON DELETE CASCADE,
            title        VARCHAR(200) NOT NULL,
            layout       VARCHAR(10)  NOT NULL,
            instruction  TEXT,
            position     INTEGER      NOT NULL,
            created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
            deleted_at   TIMESTAMPTZ,
            CONSTRAINT ck_appraisal_sections_position CHECK (position >= 0),
            CONSTRAINT ck_appraisal_sections_layout CHECK (layout IN ('SINGLE', 'PERIOD', 'LIST'))
        )
        """
    )
    op.execute("CREATE INDEX idx_appraisal_sections_page ON appraisal_sections (page_id, position)")
    op.execute(
        """
        CREATE TABLE appraisal_fields (
            field_id     UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            section_id   UUID         NOT NULL REFERENCES appraisal_sections (section_id) ON DELETE CASCADE,
            code         VARCHAR(100) NOT NULL,
            name         VARCHAR(200) NOT NULL,
            source_type  VARCHAR(20)  NOT NULL,
            data_type    VARCHAR(20)  NOT NULL,
            options      JSONB,
            hint         TEXT,
            source_key   VARCHAR(100),
            formula_key  VARCHAR(100),
            position     INTEGER      NOT NULL,
            created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
            deleted_at   TIMESTAMPTZ,
            CONSTRAINT ck_appraisal_fields_position CHECK (position >= 0),
            CONSTRAINT ck_appraisal_fields_source_type
                CHECK (source_type IN ('SYSTEM', 'EXTRACT', 'FORMULA', 'COMMENTARY')),
            CONSTRAINT ck_appraisal_fields_data_type
                CHECK (data_type IN ('MONEY', 'PERCENT', 'NUMBER', 'TEXT', 'DATE', 'BOOLEAN', 'CHOICE')),
            CONSTRAINT ck_appraisal_fields_code CHECK (code ~ '^[a-z][a-z0-9_]*$'),
            CONSTRAINT ck_appraisal_fields_source_key CHECK ((source_type = 'SYSTEM') = (source_key IS NOT NULL)),
            CONSTRAINT ck_appraisal_fields_formula_key CHECK ((source_type = 'FORMULA') = (formula_key IS NOT NULL)),
            CONSTRAINT ck_appraisal_fields_options CHECK ((data_type = 'CHOICE') = (options IS NOT NULL))
        )
        """
    )
    op.execute("CREATE INDEX idx_appraisal_fields_section ON appraisal_fields (section_id, position)")
    op.execute(
        "CREATE UNIQUE INDEX uq_appraisal_fields_section_code ON appraisal_fields (section_id, code) "
        "WHERE deleted_at IS NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_appraisal_fields_section_commentary ON appraisal_fields (section_id) "
        "WHERE source_type = 'COMMENTARY'"
    )

    # ---- 5: hồ sơ dùng template nào ---------------------------------------------
    op.execute(
        """
        CREATE TABLE appraisal_workspace_templates (
            workspace_id  UUID        PRIMARY KEY REFERENCES workspaces (workspace_id),
            template_id   UUID        NOT NULL REFERENCES appraisal_templates (template_id),
            created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )

    # ---- 6-9: chỉ thêm dòng -----------------------------------------------------
    op.execute(
        """
        CREATE TABLE appraisal_generations (
            generation_id       UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            workspace_id        UUID        NOT NULL REFERENCES workspaces (workspace_id),
            section_id          UUID        NOT NULL REFERENCES appraisal_sections (section_id),
            turn_id             UUID        UNIQUE REFERENCES interaction_turns (turn_id),
            requested_by        UUID        REFERENCES users (user_id),
            hint                TEXT,
            fields_used         JSONB       NOT NULL,
            source_fingerprint  VARCHAR(64),
            system_flags        JSONB       NOT NULL DEFAULT '[]'::jsonb,
            created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX idx_appraisal_generations_ws_section ON appraisal_generations "
        "(workspace_id, section_id, created_at DESC)"
    )
    op.execute(
        """
        CREATE TABLE appraisal_field_values (
            value_id       UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            generation_id  UUID        NOT NULL REFERENCES appraisal_generations (generation_id),
            field_id       UUID        NOT NULL REFERENCES appraisal_fields (field_id),
            period         VARCHAR(10),
            row_index      INTEGER,
            value_text     TEXT,
            value_number   NUMERIC,
            evidence_id    UUID        REFERENCES evidences (evidence_id),
            flags          JSONB       NOT NULL DEFAULT '[]'::jsonb,
            CONSTRAINT ck_appraisal_field_values_period CHECK (period IS NULL OR period ~ '^[0-9]{4}(-6T|-Q[1-4])?$'),
            CONSTRAINT ck_appraisal_field_values_row_index CHECK (row_index IS NULL OR row_index >= 0)
        )
        """
    )
    op.execute("CREATE INDEX idx_appraisal_field_values_generation ON appraisal_field_values (generation_id)")
    op.execute(
        """
        CREATE TABLE appraisal_page_versions (
            version_id       UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            workspace_id     UUID        NOT NULL REFERENCES workspaces (workspace_id),
            page_id          UUID        NOT NULL REFERENCES appraisal_pages (page_id),
            version_no       INTEGER     NOT NULL,
            doc              JSONB       NOT NULL,
            base_version_no  INTEGER,
            saved_by         UUID        REFERENCES users (user_id),
            saved_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_appraisal_page_versions_version_no CHECK (version_no >= 1)
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_appraisal_page_versions_no ON appraisal_page_versions "
        "(workspace_id, page_id, version_no)"
    )
    op.execute(
        """
        CREATE TABLE appraisal_block_events (
            event_id         UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            workspace_id     UUID        NOT NULL REFERENCES workspaces (workspace_id),
            page_id          UUID        NOT NULL REFERENCES appraisal_pages (page_id),
            block_id         VARCHAR(64) NOT NULL,
            field_id         UUID        REFERENCES appraisal_fields (field_id),
            actor_type       VARCHAR(10) NOT NULL,
            user_id          UUID        REFERENCES users (user_id),
            action           VARCHAR(30) NOT NULL,
            generation_id    UUID        REFERENCES appraisal_generations (generation_id),
            page_version_id  UUID        REFERENCES appraisal_page_versions (version_id),
            content          JSONB,
            reasons          feedback_reason_enum[],
            comment          TEXT,
            created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_appraisal_block_events_actor_type CHECK (actor_type IN ('AI', 'SYSTEM', 'USER')),
            CONSTRAINT ck_appraisal_block_events_action CHECK (action IN (
                'GENERATE', 'REGENERATE', 'GENERATION_FAILED', 'DISABLE', 'ENABLE', 'CREATE', 'EDIT', 'MOVE',
                'HIDE', 'UNHIDE', 'REMOVE_FROM_PAGE', 'RESOLVE_CONFLICT'
            )),
            CONSTRAINT ck_appraisal_block_events_user_actor CHECK (actor_type <> 'USER' OR user_id IS NOT NULL)
        )
        """
    )
    op.execute(
        "CREATE INDEX idx_appraisal_block_events_page ON appraisal_block_events "
        "(workspace_id, page_id, created_at DESC)"
    )
    op.execute(
        "CREATE INDEX idx_appraisal_block_events_field ON appraisal_block_events "
        "(workspace_id, field_id, created_at DESC) WHERE field_id IS NOT NULL"
    )
    op.execute(
        "CREATE INDEX idx_appraisal_block_events_generation ON appraisal_block_events (generation_id) "
        "WHERE generation_id IS NOT NULL"
    )

    # ---- trigger ----------------------------------------------------------------
    for table in _MUTABLE_TABLES:
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_updated_at
            BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION set_updated_at()
            """
        )
    for table in _APPEND_ONLY_TABLES:
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_append_only
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION forbid_modification()
            """
        )
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_no_truncate
            BEFORE TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION forbid_modification()
            """
        )


def downgrade() -> None:
    # DROP TABLE kéo theo trigger và index của bảng; thứ tự ngược chiều khóa ngoại.
    for table in (
        "appraisal_block_events",
        "appraisal_page_versions",
        "appraisal_field_values",
        "appraisal_generations",
        "appraisal_workspace_templates",
        "appraisal_fields",
        "appraisal_sections",
        "appraisal_pages",
        "appraisal_templates",
    ):
        op.execute(f"DROP TABLE IF EXISTS {table}")
