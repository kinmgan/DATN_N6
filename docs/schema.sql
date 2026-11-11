-- =====================================================================
-- Schema PostgreSQL cho hệ thống thẩm định hồ sơ vay + RAG tri thức
-- Sinh từ: biểu đồ lớp thiết kế toàn hệ thống + đặc tả thuộc tính
-- Yêu cầu: PostgreSQL 13+ (gen_random_uuid có sẵn), extension pgvector
-- =====================================================================

BEGIN;

CREATE EXTENSION IF NOT EXISTS vector;   -- pgvector, dùng cho DocumentChunk.vector

-- ---------------------------------------------------------------------
-- 1. ENUM
-- ---------------------------------------------------------------------
CREATE TYPE workspace_status           AS ENUM ('CREATED', 'READY', 'CLOSED');
CREATE TYPE application_status         AS ENUM ('ONBOARDED', 'IN_PROCESSING', 'CLOSED');
CREATE TYPE rating_enum                AS ENUM ('GOOD', 'BAD');
CREATE TYPE turn_status                AS ENUM ('RECEIVED', 'PROCESSING', 'COMPLETED', 'OUT_OF_SCOPE', 'CANCELED', 'FAILED');
CREATE TYPE document_processing_status AS ENUM ('PENDING', 'TEXT_EXTRACTED', 'INDEXED', 'FAILED');
CREATE TYPE user_role                  AS ENUM ('ADMIN', 'ANALYST');
CREATE TYPE assignment_status          AS ENUM ('ASSIGNED', 'REVOKED', 'SUSPENDED');
CREATE TYPE source_system_status       AS ENUM ('HEALTHY', 'UNAVAILABLE', 'MAINTENANCE');
CREATE TYPE run_status                 AS ENUM ('RUNNING', 'COMPLETED', 'FAILED', 'CANCELED');
CREATE TYPE termination_reason         AS ENUM (
    'GOAL_REACHED', 'ANSWERED_FROM_CONTEXT', 'MAX_STEPS_EXCEEDED', 'USER_ABORTED', 'TIMEOUT',
    'EXTERNAL_SOURCE_ERROR', 'INSUFFICIENT_EVIDENCE', 'SYSTEM_CRASH'
);
CREATE TYPE feedback_reason_enum       AS ENUM (
    'WRONG_CITATION', 'HALLUCINATED_EVIDENCE', 'MISSING_EVIDENCE', 'OUTDATED_SOURCE',
    'CALCULATION_ERROR', 'WRONG_SCOPE_AGGREGATION', 'UNJUSTIFIED_REASONING',
    'POLICY_VIOLATION', 'CONTRADICTORY_CONCLUSION', 'OTHER'
);

-- ---------------------------------------------------------------------
-- 2. NGƯỜI DÙNG
-- ---------------------------------------------------------------------
CREATE TABLE users (
    user_id        UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    username       VARCHAR(100) NOT NULL UNIQUE,
    email          VARCHAR(255) NOT NULL UNIQUE,
    password_hash  VARCHAR(255) NOT NULL,
    role           user_role    NOT NULL,
    is_active      BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- 3. DOANH NGHIỆP / HỒ SƠ VAY / WORKSPACE
-- ---------------------------------------------------------------------
CREATE TABLE companies (
    company_id           UUID           PRIMARY KEY DEFAULT gen_random_uuid(),
    company_name         VARCHAR(255)   NOT NULL,
    charter_capital      NUMERIC(20, 2) CHECK (charter_capital >= 0),   -- VND
    company_type         VARCHAR(100),          -- CP, TNHH 1TV, TNHH 2TV+, DNTN...
    legal_representative VARCHAR(255),
    tax_code             VARCHAR(20)    NOT NULL UNIQUE,
    cif_code             VARCHAR(50)    UNIQUE,
    business_address     TEXT,
    industry             VARCHAR(255),
    established_date     DATE
);

CREATE TABLE credit_applications (
    application_id   UUID           PRIMARY KEY DEFAULT gen_random_uuid(),   -- mã từ LOS
    company_id       UUID           NOT NULL REFERENCES companies (company_id),
    requested_amount NUMERIC(20, 2) NOT NULL CHECK (requested_amount > 0),
    currency         VARCHAR(3)     NOT NULL DEFAULT 'VND',
    loan_term_months INTEGER        NOT NULL CHECK (loan_term_months > 0),
    loan_purpose     TEXT,
    status           application_status NOT NULL DEFAULT 'ONBOARDED',
    onboard_at       TIMESTAMPTZ    NOT NULL DEFAULT now(),
    facility_type    VARCHAR(100)   NOT NULL,   -- vay món, hạn mức, thấu chi, bảo lãnh
    has_collateral   BOOLEAN        NOT NULL DEFAULT FALSE
);
CREATE INDEX idx_credit_applications_company ON credit_applications (company_id);

CREATE TABLE workspaces (
    workspace_id          UUID             PRIMARY KEY DEFAULT gen_random_uuid(),
    credit_application_id UUID             NOT NULL UNIQUE      -- 1 hồ sơ có tối đa 1 workspace
                                           REFERENCES credit_applications (application_id),
    title                 VARCHAR(255)     NOT NULL,
    status                workspace_status NOT NULL DEFAULT 'CREATED',
    created_at            TIMESTAMPTZ      NOT NULL DEFAULT now()
);

CREATE TABLE workspace_assignments (
    assignment_id UUID              PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id  UUID              NOT NULL REFERENCES workspaces (workspace_id),
    admin_id      UUID              NOT NULL REFERENCES users (user_id),  -- người phân công (role ADMIN)
    analyst_id    UUID              NOT NULL REFERENCES users (user_id),  -- người được phân công (role ANALYST)
    assigned_at   TIMESTAMPTZ       NOT NULL DEFAULT now(),
    unassigned_at TIMESTAMPTZ,
    status        assignment_status NOT NULL DEFAULT 'ASSIGNED',
    CHECK (unassigned_at IS NULL OR unassigned_at >= assigned_at)
);
CREATE INDEX idx_wa_workspace ON workspace_assignments (workspace_id);
CREATE INDEX idx_wa_analyst   ON workspace_assignments (analyst_id);
CREATE INDEX idx_wa_admin     ON workspace_assignments (admin_id);

-- ---------------------------------------------------------------------
-- 4a. NỘI DUNG TỆP VẬT LÝ (dùng chung cho tài liệu hồ sơ và tài liệu tri thức)
-- ---------------------------------------------------------------------
CREATE TABLE document_contents (
    content_id     UUID                       PRIMARY KEY DEFAULT gen_random_uuid(),
    content_hash   CHAR(64)                   NOT NULL UNIQUE,     -- SHA-256 (hex), chống trùng lặp
    mime_type      VARCHAR(100)               NOT NULL,
    raw_storage_uri TEXT                      NOT NULL,            -- MinIO
    file_size_bytes BIGINT                    NOT NULL CHECK (file_size_bytes >= 0),
    page_count     INTEGER                    CHECK (page_count >= 0),
    created_at     TIMESTAMPTZ                NOT NULL DEFAULT now(),
    status         document_processing_status NOT NULL DEFAULT 'PENDING',   -- PENDING -> TEXT_EXTRACTED -> INDEXED | FAILED
    text_ocr_uri   TEXT                                            -- MinIO, null đến khi trích xuất xong
);

-- ---------------------------------------------------------------------
-- 4. TÀI LIỆU HỒ SƠ VAY
-- ---------------------------------------------------------------------
CREATE TABLE source_documents (
    doc_id         UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id UUID         NOT NULL REFERENCES credit_applications (application_id),
    workspace_id   UUID         REFERENCES workspaces (workspace_id),
    content_id     UUID         REFERENCES document_contents (content_id),
    doc_title      VARCHAR(500) NOT NULL,
    document_type  VARCHAR(100),               -- báo cáo tài chính, nghị quyết HĐQT...
    source_url     TEXT         NOT NULL,      -- URI/URL tệp ở hệ thống nguồn (DMS/R2), chỉ để truy vết & đồng bộ
    synced_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
    UNIQUE (application_id, source_url),       -- một hồ sơ vay không trùng đường dẫn tệp nguồn
    UNIQUE (workspace_id, content_id)          -- một workspace không có hai tài liệu trùng tệp
);
CREATE INDEX idx_source_documents_application ON source_documents (application_id);
CREATE INDEX idx_source_documents_workspace   ON source_documents (workspace_id);
CREATE INDEX idx_source_documents_content     ON source_documents (content_id);

-- ---------------------------------------------------------------------
-- 5. TRI THỨC (KNOWLEDGE BASE)
-- ---------------------------------------------------------------------
CREATE TABLE knowledge_categories (
    knowledge_category_id UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    title                 VARCHAR(255) NOT NULL,
    created_at            TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE knowledge_documents (
    doc_id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    knowledge_category_id UUID NOT NULL REFERENCES knowledge_categories (knowledge_category_id)
);
CREATE INDEX idx_knowledge_documents_category ON knowledge_documents (knowledge_category_id);

CREATE TABLE knowledge_document_versions (
    version_id            UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    knowledge_document_id UUID        NOT NULL REFERENCES knowledge_documents (doc_id),
    content_id            UUID        NOT NULL REFERENCES document_contents (content_id),
    version_number        INTEGER     NOT NULL CHECK (version_number > 0),
    title                 VARCHAR(500) NOT NULL,
    effective_date        DATE,
    expiry_date           DATE,
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (knowledge_document_id, version_number),
    CHECK (expiry_date IS NULL OR effective_date IS NULL OR expiry_date >= effective_date)
);
CREATE INDEX idx_kdv_content ON knowledge_document_versions (content_id);

-- ---------------------------------------------------------------------
-- 5b. LƯỢT ĐIỀU TRA CỦA AGENT (tạo trước vì interaction_turns tham chiếu tới)
-- ---------------------------------------------------------------------
CREATE TABLE investigation_runs (
    run_id             UUID               PRIMARY KEY DEFAULT gen_random_uuid(),
    status             run_status         NOT NULL DEFAULT 'RUNNING',
    iteration_steps    INTEGER            NOT NULL DEFAULT 0 CHECK (iteration_steps >= 0),
    created_at         TIMESTAMPTZ        NOT NULL DEFAULT now(),
    completed_at       TIMESTAMPTZ,
    termination_reason termination_reason,
    model_name         VARCHAR(100),
    model_params       JSONB,
    CHECK (completed_at IS NULL OR completed_at >= created_at)
);

-- ---------------------------------------------------------------------
-- 6. HỘI THOẠI / LƯỢT TƯƠNG TÁC
-- ---------------------------------------------------------------------
CREATE TABLE conversation_threads (
    thread_id    UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id UUID         NOT NULL REFERENCES workspaces (workspace_id) ON DELETE CASCADE,  -- composition
    title        VARCHAR(500),
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX idx_threads_workspace ON conversation_threads (workspace_id);

CREATE TABLE interaction_turns (
    turn_id      UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    thread_id    UUID        NOT NULL REFERENCES conversation_threads (thread_id) ON DELETE CASCADE,  -- composition
    user_id      UUID        NOT NULL REFERENCES users (user_id),
    investigation_run_id UUID UNIQUE REFERENCES investigation_runs (run_id),  -- 0..1, turn khởi tạo run
    user_query   TEXT        NOT NULL,
    final_answer TEXT,
    status       turn_status NOT NULL DEFAULT 'RECEIVED',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_turns_thread ON interaction_turns (thread_id, created_at);
CREATE INDEX idx_turns_user   ON interaction_turns (user_id);

-- ---------------------------------------------------------------------
-- 7. AGENT ĐIỀU TRA / BẰNG CHỨNG / TRÍCH DẪN
-- ---------------------------------------------------------------------
CREATE TABLE evidences (
    evidence_id       UUID             PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id            UUID             NOT NULL REFERENCES investigation_runs (run_id) ON DELETE CASCADE,
    extracted_content TEXT             NOT NULL,
    reasoning_notes   TEXT,
    confidence_score  DOUBLE PRECISION
);
CREATE INDEX idx_evidences_run ON evidences (run_id);

CREATE TABLE citations (
    citation_id   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    evidence_id   UUID NOT NULL REFERENCES evidences (evidence_id) ON DELETE CASCADE,  -- Evidence 1 : 1..* Citation
    quote_snippet TEXT NOT NULL
);
CREATE INDEX idx_citations_evidence ON citations (evidence_id);

-- ---------------------------------------------------------------------
-- 8. TRUY VẤN NGUỒN NGOÀI
-- ---------------------------------------------------------------------
CREATE TABLE external_source_systems (
    external_source_system_id UUID                 PRIMARY KEY DEFAULT gen_random_uuid(),
    system_name               VARCHAR(255)         NOT NULL,
    system_code               VARCHAR(50)          NOT NULL UNIQUE,
    description               TEXT,
    status                    source_system_status NOT NULL DEFAULT 'HEALTHY'
);

CREATE TABLE external_query_records (
    record_id                 UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id              UUID        NOT NULL REFERENCES workspaces (workspace_id) ON DELETE CASCADE,
    external_source_system_id UUID        NOT NULL REFERENCES external_source_systems (external_source_system_id),
    user_id                   UUID        REFERENCES users (user_id),                         -- truy vấn do người thực hiện
    run_id                    UUID        REFERENCES investigation_runs (run_id) ON DELETE CASCADE,  -- hoặc do agent thực hiện
    lookup_key                VARCHAR(500) NOT NULL,
    response_result           JSONB,
    response_status           VARCHAR(100),
    queried_at                TIMESTAMPTZ NOT NULL DEFAULT now(),
    start_date                DATE,
    end_date                  DATE,
    CHECK (num_nonnulls(user_id, run_id) = 1),         -- đúng một: người HOẶC agent
    CHECK (end_date IS NULL OR start_date IS NULL OR end_date >= start_date)
);
CREATE INDEX idx_eqr_workspace ON external_query_records (workspace_id);
CREATE INDEX idx_eqr_source    ON external_query_records (external_source_system_id);
CREATE INDEX idx_eqr_user      ON external_query_records (user_id);
CREATE INDEX idx_eqr_run       ON external_query_records (run_id);

-- ---------------------------------------------------------------------
-- 9. CHUNK TÀI LIỆU (RAG)
-- ---------------------------------------------------------------------
CREATE TABLE document_chunks (
    chunk_id         UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    content_id       UUID         NOT NULL REFERENCES document_contents (content_id) ON DELETE CASCADE,
    chunk_text       TEXT         NOT NULL,
    page_number      INTEGER      CHECK (page_number > 0),
    paragraph_index  INTEGER      CHECK (paragraph_index >= 0),
    bounding_boxes   JSONB,
    embedding        vector(1024),                 -- ĐỔI số chiều theo model embedding bạn dùng
    embedding_model  VARCHAR(100),
    embedding_dim    INTEGER      CHECK (embedding_dim > 0),
    CHECK (embedding IS NULL OR embedding_dim IS NULL OR vector_dims(embedding) = embedding_dim)
);
CREATE INDEX idx_chunks_content ON document_chunks (content_id);
CREATE INDEX idx_chunks_embedding ON document_chunks USING hnsw (embedding vector_cosine_ops);

-- ---------------------------------------------------------------------
-- 10. THAM CHIẾU TRÍCH DẪN
-- ---------------------------------------------------------------------
CREATE TABLE citation_references (
    source_id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    citation_id           UUID NOT NULL UNIQUE                 -- Citation 1 : 1 CitationReference
                               REFERENCES citations (citation_id) ON DELETE CASCADE,
    document_chunk_id     UUID REFERENCES document_chunks (chunk_id),
    external_query_record_id UUID REFERENCES external_query_records (record_id),
    CHECK (num_nonnulls(document_chunk_id, external_query_record_id) = 1)  -- trỏ tới chunk HOẶC bản ghi truy vấn ngoài
);
CREATE INDEX idx_cr_chunk  ON citation_references (document_chunk_id);
CREATE INDEX idx_cr_record ON citation_references (external_query_record_id);

-- ---------------------------------------------------------------------
-- 11. DẤU TRANG / PHẢN HỒI
-- ---------------------------------------------------------------------
CREATE TABLE bookmarks (
    bookmark_id UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID        NOT NULL REFERENCES users (user_id),
    turn_id     UUID        NOT NULL REFERENCES interaction_turns (turn_id) ON DELETE CASCADE,
    note        TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, turn_id)
);
CREATE INDEX idx_bookmarks_turn ON bookmarks (turn_id);

CREATE TABLE feedbacks (
    feedback_id UUID                   PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID                   NOT NULL REFERENCES users (user_id),
    turn_id     UUID                   NOT NULL REFERENCES interaction_turns (turn_id) ON DELETE CASCADE,
    rating      rating_enum            NOT NULL,
    reasons     feedback_reason_enum[] NOT NULL DEFAULT '{}',
    comment     TEXT,
    created_at  TIMESTAMPTZ            NOT NULL DEFAULT now(),
    UNIQUE (user_id, turn_id)
);
CREATE INDEX idx_feedbacks_turn ON feedbacks (turn_id);

COMMIT;
