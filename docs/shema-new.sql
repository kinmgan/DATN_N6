--
-- PostgreSQL database dump
--

\restrict 8RZ9R6OOOGuj06slXhlYxf0rMkcqbE7I8jD4VH3edaGtUwMyASd93fnugMXaqsS

-- Dumped from database version 16.15 (Debian 16.15-1.pgdg12+2)
-- Dumped by pg_dump version 17.9

-- Started on 2026-12-10 09:56:45

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- TOC entry 5 (class 2615 OID 2200)
-- Name: public; Type: SCHEMA; Schema: -; Owner: pg_database_owner
--

CREATE SCHEMA public;


ALTER SCHEMA public OWNER TO pg_database_owner;

--
-- TOC entry 4077 (class 0 OID 0)
-- Dependencies: 5
-- Name: SCHEMA public; Type: COMMENT; Schema: -; Owner: pg_database_owner
--

COMMENT ON SCHEMA public IS 'standard public schema';


--
-- TOC entry 1003 (class 1247 OID 16730)
-- Name: application_status; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.application_status AS ENUM (
    'ONBOARDED',
    'IN_PROCESSING',
    'CLOSED'
);


ALTER TYPE public.application_status OWNER TO credit;

--
-- TOC entry 1018 (class 1247 OID 16772)
-- Name: assignment_status; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.assignment_status AS ENUM (
    'ASSIGNED',
    'REVOKED',
    'SUSPENDED'
);


ALTER TYPE public.assignment_status OWNER TO credit;

--
-- TOC entry 1012 (class 1247 OID 16756)
-- Name: document_processing_status; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.document_processing_status AS ENUM (
    'PENDING',
    'TEXT_EXTRACTED',
    'INDEXED',
    'FAILED'
);


ALTER TYPE public.document_processing_status OWNER TO credit;

--
-- TOC entry 1030 (class 1247 OID 16814)
-- Name: feedback_reason_enum; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.feedback_reason_enum AS ENUM (
    'WRONG_CITATION',
    'HALLUCINATED_EVIDENCE',
    'MISSING_EVIDENCE',
    'OUTDATED_SOURCE',
    'CALCULATION_ERROR',
    'WRONG_SCOPE_AGGREGATION',
    'UNJUSTIFIED_REASONING',
    'POLICY_VIOLATION',
    'CONTRADICTORY_CONCLUSION',
    'OTHER'
);


ALTER TYPE public.feedback_reason_enum OWNER TO credit;

--
-- TOC entry 1006 (class 1247 OID 16738)
-- Name: rating_enum; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.rating_enum AS ENUM (
    'GOOD',
    'BAD'
);


ALTER TYPE public.rating_enum OWNER TO credit;

--
-- TOC entry 1024 (class 1247 OID 16788)
-- Name: run_status; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.run_status AS ENUM (
    'RUNNING',
    'COMPLETED',
    'FAILED',
    'CANCELED'
);


ALTER TYPE public.run_status OWNER TO credit;

--
-- TOC entry 1021 (class 1247 OID 16780)
-- Name: source_system_status; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.source_system_status AS ENUM (
    'HEALTHY',
    'UNAVAILABLE',
    'MAINTENANCE'
);


ALTER TYPE public.source_system_status OWNER TO credit;

--
-- TOC entry 1027 (class 1247 OID 16798)
-- Name: termination_reason; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.termination_reason AS ENUM (
    'GOAL_REACHED',
    'MAX_STEPS_EXCEEDED',
    'USER_ABORTED',
    'TIMEOUT',
    'EXTERNAL_SOURCE_ERROR',
    'INSUFFICIENT_EVIDENCE',
    'SYSTEM_CRASH',
    'ANSWERED_FROM_CONTEXT'
);


ALTER TYPE public.termination_reason OWNER TO credit;

--
-- TOC entry 1009 (class 1247 OID 16744)
-- Name: turn_status; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.turn_status AS ENUM (
    'RECEIVED',
    'PROCESSING',
    'COMPLETED',
    'OUT_OF_SCOPE',
    'FAILED',
    'CANCELED'
);


ALTER TYPE public.turn_status OWNER TO credit;

--
-- TOC entry 1015 (class 1247 OID 16766)
-- Name: user_role; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.user_role AS ENUM (
    'ADMIN',
    'ANALYST'
);


ALTER TYPE public.user_role OWNER TO credit;

--
-- TOC entry 1000 (class 1247 OID 16723)
-- Name: workspace_status; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.workspace_status AS ENUM (
    'CREATED',
    'READY',
    'CLOSED'
);


ALTER TYPE public.workspace_status OWNER TO credit;

--
-- TOC entry 347 (class 1255 OID 17236)
-- Name: forbid_modification(); Type: FUNCTION; Schema: public; Owner: credit
--

CREATE FUNCTION public.forbid_modification() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
        BEGIN
            RAISE EXCEPTION '% on % is not allowed: append-only audit table', TG_OP, TG_TABLE_NAME
                USING ERRCODE = 'restrict_violation';
        END;
        $$;


ALTER FUNCTION public.forbid_modification() OWNER TO credit;

--
-- TOC entry 349 (class 1255 OID 17234)
-- Name: set_updated_at(); Type: FUNCTION; Schema: public; Owner: credit
--

CREATE FUNCTION public.set_updated_at() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$;


ALTER FUNCTION public.set_updated_at() OWNER TO credit;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- TOC entry 216 (class 1259 OID 16389)
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


ALTER TABLE public.alembic_version OWNER TO credit;

--
-- TOC entry 246 (class 1259 OID 524673)
-- Name: appraisal_block_events; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.appraisal_block_events (
    event_id uuid DEFAULT gen_random_uuid() NOT NULL,
    workspace_id uuid NOT NULL,
    page_id uuid NOT NULL,
    block_id character varying(64) NOT NULL,
    field_id uuid,
    actor_type character varying(10) NOT NULL,
    user_id uuid,
    action character varying(30) NOT NULL,
    generation_id uuid,
    page_version_id uuid,
    content jsonb,
    reasons public.feedback_reason_enum[],
    comment text,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_appraisal_block_events_action CHECK (((action)::text = ANY ((ARRAY['GENERATE'::character varying, 'REGENERATE'::character varying, 'GENERATION_FAILED'::character varying, 'DISABLE'::character varying, 'ENABLE'::character varying, 'CREATE'::character varying, 'EDIT'::character varying, 'MOVE'::character varying, 'HIDE'::character varying, 'UNHIDE'::character varying, 'REMOVE_FROM_PAGE'::character varying, 'RESOLVE_CONFLICT'::character varying])::text[]))),
    CONSTRAINT ck_appraisal_block_events_actor_type CHECK (((actor_type)::text = ANY ((ARRAY['AI'::character varying, 'SYSTEM'::character varying, 'USER'::character varying])::text[]))),
    CONSTRAINT ck_appraisal_block_events_user_actor CHECK ((((actor_type)::text <> 'USER'::text) OR (user_id IS NOT NULL)))
);


ALTER TABLE public.appraisal_block_events OWNER TO credit;

--
-- TOC entry 244 (class 1259 OID 524608)
-- Name: appraisal_field_values; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.appraisal_field_values (
    value_id uuid DEFAULT gen_random_uuid() NOT NULL,
    generation_id uuid NOT NULL,
    field_id uuid NOT NULL,
    period character varying(10),
    row_index integer,
    value_text text,
    value_number numeric,
    evidence_id uuid,
    flags jsonb DEFAULT '[]'::jsonb NOT NULL,
    CONSTRAINT ck_appraisal_field_values_period CHECK (((period IS NULL) OR ((period)::text ~ '^[0-9]{4}(-6T|-Q[1-4])?$'::text))),
    CONSTRAINT ck_appraisal_field_values_row_index CHECK (((row_index IS NULL) OR (row_index >= 0)))
);


ALTER TABLE public.appraisal_field_values OWNER TO credit;

--
-- TOC entry 241 (class 1259 OID 524524)
-- Name: appraisal_fields; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.appraisal_fields (
    field_id uuid DEFAULT gen_random_uuid() NOT NULL,
    section_id uuid NOT NULL,
    code character varying(100) NOT NULL,
    name character varying(200) NOT NULL,
    source_type character varying(20) NOT NULL,
    data_type character varying(20) NOT NULL,
    options jsonb,
    hint text,
    source_key character varying(100),
    formula_key character varying(100),
    "position" integer NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    CONSTRAINT ck_appraisal_fields_code CHECK (((code)::text ~ '^[a-z][a-z0-9_]*$'::text)),
    CONSTRAINT ck_appraisal_fields_data_type CHECK (((data_type)::text = ANY ((ARRAY['MONEY'::character varying, 'PERCENT'::character varying, 'NUMBER'::character varying, 'TEXT'::character varying, 'DATE'::character varying, 'BOOLEAN'::character varying, 'CHOICE'::character varying])::text[]))),
    CONSTRAINT ck_appraisal_fields_formula_key CHECK ((((source_type)::text = 'FORMULA'::text) = (formula_key IS NOT NULL))),
    CONSTRAINT ck_appraisal_fields_options CHECK ((((data_type)::text = 'CHOICE'::text) = (options IS NOT NULL))),
    CONSTRAINT ck_appraisal_fields_position CHECK (("position" >= 0)),
    CONSTRAINT ck_appraisal_fields_source_key CHECK ((((source_type)::text = 'SYSTEM'::text) = (source_key IS NOT NULL))),
    CONSTRAINT ck_appraisal_fields_source_type CHECK (((source_type)::text = ANY ((ARRAY['SYSTEM'::character varying, 'EXTRACT'::character varying, 'FORMULA'::character varying, 'COMMENTARY'::character varying])::text[])))
);


ALTER TABLE public.appraisal_fields OWNER TO credit;

--
-- TOC entry 243 (class 1259 OID 524565)
-- Name: appraisal_generations; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.appraisal_generations (
    generation_id uuid DEFAULT gen_random_uuid() NOT NULL,
    workspace_id uuid NOT NULL,
    section_id uuid NOT NULL,
    turn_id uuid,
    requested_by uuid,
    hint text,
    fields_used jsonb NOT NULL,
    source_fingerprint character varying(64),
    system_flags jsonb DEFAULT '[]'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.appraisal_generations OWNER TO credit;

--
-- TOC entry 245 (class 1259 OID 524643)
-- Name: appraisal_page_versions; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.appraisal_page_versions (
    version_id uuid DEFAULT gen_random_uuid() NOT NULL,
    workspace_id uuid NOT NULL,
    page_id uuid NOT NULL,
    version_no integer NOT NULL,
    doc jsonb NOT NULL,
    base_version_no integer,
    saved_by uuid,
    saved_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_appraisal_page_versions_version_no CHECK ((version_no >= 1))
);


ALTER TABLE public.appraisal_page_versions OWNER TO credit;

--
-- TOC entry 239 (class 1259 OID 524490)
-- Name: appraisal_pages; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.appraisal_pages (
    page_id uuid DEFAULT gen_random_uuid() NOT NULL,
    template_id uuid NOT NULL,
    title character varying(200) NOT NULL,
    "position" integer NOT NULL,
    show_condition character varying(30),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    CONSTRAINT ck_appraisal_pages_position CHECK (("position" >= 0)),
    CONSTRAINT ck_appraisal_pages_show_condition CHECK (((show_condition IS NULL) OR ((show_condition)::text = 'HAS_COLLATERAL'::text)))
);


ALTER TABLE public.appraisal_pages OWNER TO credit;

--
-- TOC entry 240 (class 1259 OID 524506)
-- Name: appraisal_sections; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.appraisal_sections (
    section_id uuid DEFAULT gen_random_uuid() NOT NULL,
    page_id uuid NOT NULL,
    title character varying(200) NOT NULL,
    layout character varying(10) NOT NULL,
    instruction text,
    "position" integer NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    CONSTRAINT ck_appraisal_sections_layout CHECK (((layout)::text = ANY ((ARRAY['SINGLE'::character varying, 'PERIOD'::character varying, 'LIST'::character varying])::text[]))),
    CONSTRAINT ck_appraisal_sections_position CHECK (("position" >= 0))
);


ALTER TABLE public.appraisal_sections OWNER TO credit;

--
-- TOC entry 238 (class 1259 OID 524472)
-- Name: appraisal_templates; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.appraisal_templates (
    template_id uuid DEFAULT gen_random_uuid() NOT NULL,
    name character varying(200) NOT NULL,
    description text,
    is_active boolean DEFAULT false NOT NULL,
    created_by uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    deleted_at timestamp with time zone,
    CONSTRAINT ck_appraisal_templates_active_not_deleted CHECK ((NOT (is_active AND (deleted_at IS NOT NULL))))
);


ALTER TABLE public.appraisal_templates OWNER TO credit;

--
-- TOC entry 242 (class 1259 OID 524549)
-- Name: appraisal_workspace_templates; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.appraisal_workspace_templates (
    workspace_id uuid NOT NULL,
    template_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.appraisal_workspace_templates OWNER TO credit;

--
-- TOC entry 236 (class 1259 OID 17189)
-- Name: bookmarks; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.bookmarks (
    bookmark_id uuid DEFAULT gen_random_uuid() NOT NULL,
    user_id uuid NOT NULL,
    turn_id uuid NOT NULL,
    note text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.bookmarks OWNER TO credit;

--
-- TOC entry 235 (class 1259 OID 17163)
-- Name: citation_references; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.citation_references (
    source_id uuid DEFAULT gen_random_uuid() NOT NULL,
    citation_id uuid NOT NULL,
    document_chunk_id uuid,
    external_query_record_id uuid,
    CONSTRAINT citation_references_check CHECK ((num_nonnulls(document_chunk_id, external_query_record_id) = 1))
);


ALTER TABLE public.citation_references OWNER TO credit;

--
-- TOC entry 231 (class 1259 OID 17084)
-- Name: citations; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.citations (
    citation_id uuid DEFAULT gen_random_uuid() NOT NULL,
    evidence_id uuid NOT NULL,
    quote_snippet text NOT NULL
);


ALTER TABLE public.citations OWNER TO credit;

--
-- TOC entry 218 (class 1259 OID 16849)
-- Name: companies; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.companies (
    company_id uuid DEFAULT gen_random_uuid() NOT NULL,
    company_name character varying(255) NOT NULL,
    charter_capital numeric(20,2),
    company_type character varying(100),
    legal_representative character varying(255),
    tax_code character varying(20) NOT NULL,
    cif_code character varying(50),
    business_address text,
    industry character varying(255),
    established_date date,
    CONSTRAINT companies_charter_capital_check CHECK ((charter_capital >= (0)::numeric))
);


ALTER TABLE public.companies OWNER TO credit;

--
-- TOC entry 228 (class 1259 OID 17025)
-- Name: conversation_threads; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.conversation_threads (
    thread_id uuid DEFAULT gen_random_uuid() NOT NULL,
    workspace_id uuid NOT NULL,
    title character varying(500),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.conversation_threads OWNER TO credit;

--
-- TOC entry 219 (class 1259 OID 16862)
-- Name: credit_applications; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.credit_applications (
    application_id uuid DEFAULT gen_random_uuid() NOT NULL,
    company_id uuid NOT NULL,
    requested_amount numeric(20,2) NOT NULL,
    currency character varying(3) DEFAULT 'VND'::character varying NOT NULL,
    loan_term_months integer NOT NULL,
    loan_purpose text,
    status public.application_status DEFAULT 'ONBOARDED'::public.application_status NOT NULL,
    onboard_at timestamp with time zone DEFAULT now() NOT NULL,
    facility_type character varying(100) NOT NULL,
    has_collateral boolean DEFAULT false NOT NULL,
    CONSTRAINT credit_applications_loan_term_months_check CHECK ((loan_term_months > 0)),
    CONSTRAINT credit_applications_requested_amount_check CHECK ((requested_amount > (0)::numeric))
);


ALTER TABLE public.credit_applications OWNER TO credit;

--
-- TOC entry 234 (class 1259 OID 17144)
-- Name: document_chunks; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.document_chunks (
    chunk_id uuid DEFAULT gen_random_uuid() NOT NULL,
    content_id uuid NOT NULL,
    chunk_text text NOT NULL,
    page_number integer,
    paragraph_index integer,
    bounding_boxes jsonb,
    embedding public.vector(1024),
    embedding_model character varying(100),
    embedding_dim integer,
    processing_version integer DEFAULT 1 NOT NULL,
    superseded_at timestamp with time zone,
    CONSTRAINT ck_document_chunks_processing_version CHECK ((processing_version > 0)),
    CONSTRAINT document_chunks_check CHECK (((embedding IS NULL) OR (embedding_dim IS NULL) OR (public.vector_dims(embedding) = embedding_dim))),
    CONSTRAINT document_chunks_embedding_dim_check CHECK ((embedding_dim > 0)),
    CONSTRAINT document_chunks_page_number_check CHECK ((page_number > 0)),
    CONSTRAINT document_chunks_paragraph_index_check CHECK ((paragraph_index >= 0))
);


ALTER TABLE public.document_chunks OWNER TO credit;

--
-- TOC entry 222 (class 1259 OID 16924)
-- Name: document_contents; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.document_contents (
    content_id uuid DEFAULT gen_random_uuid() NOT NULL,
    content_hash character(64) NOT NULL,
    mime_type character varying(100) NOT NULL,
    raw_storage_uri text NOT NULL,
    file_size_bytes bigint NOT NULL,
    page_count integer,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    status public.document_processing_status DEFAULT 'PENDING'::public.document_processing_status NOT NULL,
    text_ocr_uri text,
    processing_version integer DEFAULT 0 NOT NULL,
    ocr_summary jsonb,
    CONSTRAINT ck_document_contents_processing_version CHECK ((processing_version >= 0)),
    CONSTRAINT document_contents_file_size_bytes_check CHECK ((file_size_bytes >= 0)),
    CONSTRAINT document_contents_page_count_check CHECK ((page_count >= 0))
);


ALTER TABLE public.document_contents OWNER TO credit;

--
-- TOC entry 230 (class 1259 OID 17070)
-- Name: evidences; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.evidences (
    evidence_id uuid DEFAULT gen_random_uuid() NOT NULL,
    run_id uuid NOT NULL,
    extracted_content text NOT NULL,
    reasoning_notes text,
    confidence_score double precision
);


ALTER TABLE public.evidences OWNER TO credit;

--
-- TOC entry 233 (class 1259 OID 17109)
-- Name: external_query_records; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.external_query_records (
    record_id uuid DEFAULT gen_random_uuid() NOT NULL,
    workspace_id uuid NOT NULL,
    external_source_system_id uuid NOT NULL,
    user_id uuid,
    run_id uuid,
    lookup_key character varying(500) NOT NULL,
    response_result jsonb,
    response_status character varying(100),
    queried_at timestamp with time zone DEFAULT now() NOT NULL,
    start_date date,
    end_date date,
    CONSTRAINT external_query_records_check CHECK ((num_nonnulls(user_id, run_id) = 1)),
    CONSTRAINT external_query_records_check1 CHECK (((end_date IS NULL) OR (start_date IS NULL) OR (end_date >= start_date)))
);


ALTER TABLE public.external_query_records OWNER TO credit;

--
-- TOC entry 232 (class 1259 OID 17098)
-- Name: external_source_systems; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.external_source_systems (
    external_source_system_id uuid DEFAULT gen_random_uuid() NOT NULL,
    system_name character varying(255) NOT NULL,
    system_code character varying(50) NOT NULL,
    description text,
    status public.source_system_status DEFAULT 'HEALTHY'::public.source_system_status NOT NULL
);


ALTER TABLE public.external_source_systems OWNER TO credit;

--
-- TOC entry 237 (class 1259 OID 17211)
-- Name: feedbacks; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.feedbacks (
    feedback_id uuid DEFAULT gen_random_uuid() NOT NULL,
    user_id uuid NOT NULL,
    turn_id uuid NOT NULL,
    rating public.rating_enum NOT NULL,
    reasons public.feedback_reason_enum[] DEFAULT '{}'::public.feedback_reason_enum[] NOT NULL,
    comment text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.feedbacks OWNER TO credit;

--
-- TOC entry 229 (class 1259 OID 17041)
-- Name: interaction_turns; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.interaction_turns (
    turn_id uuid DEFAULT gen_random_uuid() NOT NULL,
    thread_id uuid NOT NULL,
    user_id uuid NOT NULL,
    investigation_run_id uuid,
    user_query text NOT NULL,
    final_answer text,
    status public.turn_status DEFAULT 'RECEIVED'::public.turn_status NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.interaction_turns OWNER TO credit;

--
-- TOC entry 227 (class 1259 OID 17012)
-- Name: investigation_runs; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.investigation_runs (
    run_id uuid DEFAULT gen_random_uuid() NOT NULL,
    status public.run_status DEFAULT 'RUNNING'::public.run_status NOT NULL,
    iteration_steps integer DEFAULT 0 NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    completed_at timestamp with time zone,
    termination_reason public.termination_reason,
    model_name character varying(100),
    model_params jsonb,
    CONSTRAINT investigation_runs_check CHECK (((completed_at IS NULL) OR (completed_at >= created_at))),
    CONSTRAINT investigation_runs_iteration_steps_check CHECK ((iteration_steps >= 0))
);


ALTER TABLE public.investigation_runs OWNER TO credit;

--
-- TOC entry 224 (class 1259 OID 16969)
-- Name: knowledge_categories; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.knowledge_categories (
    knowledge_category_id uuid DEFAULT gen_random_uuid() NOT NULL,
    title character varying(255) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.knowledge_categories OWNER TO credit;

--
-- TOC entry 226 (class 1259 OID 16988)
-- Name: knowledge_document_versions; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.knowledge_document_versions (
    version_id uuid DEFAULT gen_random_uuid() NOT NULL,
    knowledge_document_id uuid NOT NULL,
    content_id uuid NOT NULL,
    version_number integer NOT NULL,
    title character varying(500) NOT NULL,
    effective_date date,
    expiry_date date,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT knowledge_document_versions_check CHECK (((expiry_date IS NULL) OR (effective_date IS NULL) OR (expiry_date >= effective_date))),
    CONSTRAINT knowledge_document_versions_version_number_check CHECK ((version_number > 0))
);


ALTER TABLE public.knowledge_document_versions OWNER TO credit;

--
-- TOC entry 225 (class 1259 OID 16976)
-- Name: knowledge_documents; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.knowledge_documents (
    doc_id uuid DEFAULT gen_random_uuid() NOT NULL,
    knowledge_category_id uuid NOT NULL
);


ALTER TABLE public.knowledge_documents OWNER TO credit;

--
-- TOC entry 223 (class 1259 OID 16938)
-- Name: source_documents; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.source_documents (
    doc_id uuid DEFAULT gen_random_uuid() NOT NULL,
    application_id uuid NOT NULL,
    workspace_id uuid,
    content_id uuid,
    doc_title character varying(500) NOT NULL,
    document_type character varying(100),
    source_url text NOT NULL,
    synced_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.source_documents OWNER TO credit;

--
-- TOC entry 247 (class 1259 OID 755806)
-- Name: turn_metrics; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.turn_metrics (
    turn_id uuid NOT NULL,
    run_id uuid,
    origin character varying(20) DEFAULT 'CHAT'::character varying NOT NULL,
    model_name character varying(100),
    ttft_ms integer,
    first_text_ms integer,
    last_text_ms integer,
    total_ms integer NOT NULL,
    thinking_ms integer,
    generating_ms integer,
    tool_ms integer DEFAULT 0 NOT NULL,
    llm_calls smallint DEFAULT 0 NOT NULL,
    tool_calls smallint DEFAULT 0 NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_turn_metrics_first_last_text CHECK (((first_text_ms IS NULL) OR (last_text_ms IS NULL) OR (first_text_ms <= last_text_ms))),
    CONSTRAINT ck_turn_metrics_ttft_first_text CHECK (((ttft_ms IS NULL) OR (first_text_ms IS NULL) OR (ttft_ms <= first_text_ms)))
);


ALTER TABLE public.turn_metrics OWNER TO credit;

--
-- TOC entry 217 (class 1259 OID 16835)
-- Name: users; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.users (
    user_id uuid DEFAULT gen_random_uuid() NOT NULL,
    username character varying(100) NOT NULL,
    email character varying(255) NOT NULL,
    password_hash character varying(255) NOT NULL,
    role public.user_role NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    auth_provider character varying(20) DEFAULT 'LOCAL'::character varying NOT NULL,
    external_tenant_id character varying(64),
    external_object_id character varying(64),
    CONSTRAINT ck_users_auth_provider CHECK (((auth_provider)::text = ANY ((ARRAY['LOCAL'::character varying, 'MICROSOFT'::character varying])::text[]))),
    CONSTRAINT ck_users_external_identity CHECK (((external_tenant_id IS NULL) = (external_object_id IS NULL)))
);


ALTER TABLE public.users OWNER TO credit;

--
-- TOC entry 221 (class 1259 OID 16897)
-- Name: workspace_assignments; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.workspace_assignments (
    assignment_id uuid DEFAULT gen_random_uuid() NOT NULL,
    workspace_id uuid NOT NULL,
    admin_id uuid NOT NULL,
    analyst_id uuid NOT NULL,
    assigned_at timestamp with time zone DEFAULT now() NOT NULL,
    unassigned_at timestamp with time zone,
    status public.assignment_status DEFAULT 'ASSIGNED'::public.assignment_status NOT NULL,
    CONSTRAINT workspace_assignments_check CHECK (((unassigned_at IS NULL) OR (unassigned_at >= assigned_at)))
);


ALTER TABLE public.workspace_assignments OWNER TO credit;

--
-- TOC entry 220 (class 1259 OID 16882)
-- Name: workspaces; Type: TABLE; Schema: public; Owner: credit
--

CREATE TABLE public.workspaces (
    workspace_id uuid DEFAULT gen_random_uuid() NOT NULL,
    credit_application_id uuid NOT NULL,
    title character varying(255) NOT NULL,
    status public.workspace_status DEFAULT 'CREATED'::public.workspace_status NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.workspaces OWNER TO credit;

--
-- TOC entry 3723 (class 2606 OID 16393)
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- TOC entry 3852 (class 2606 OID 524687)
-- Name: appraisal_block_events appraisal_block_events_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_block_events
    ADD CONSTRAINT appraisal_block_events_pkey PRIMARY KEY (event_id);


--
-- TOC entry 3846 (class 2606 OID 524619)
-- Name: appraisal_field_values appraisal_field_values_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_field_values
    ADD CONSTRAINT appraisal_field_values_pkey PRIMARY KEY (value_id);


--
-- TOC entry 3834 (class 2606 OID 524540)
-- Name: appraisal_fields appraisal_fields_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_fields
    ADD CONSTRAINT appraisal_fields_pkey PRIMARY KEY (field_id);


--
-- TOC entry 3841 (class 2606 OID 524577)
-- Name: appraisal_generations appraisal_generations_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_generations
    ADD CONSTRAINT appraisal_generations_pkey PRIMARY KEY (generation_id);


--
-- TOC entry 3843 (class 2606 OID 524580)
-- Name: appraisal_generations appraisal_generations_turn_id_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_generations
    ADD CONSTRAINT appraisal_generations_turn_id_key UNIQUE (turn_id);


--
-- TOC entry 3849 (class 2606 OID 524653)
-- Name: appraisal_page_versions appraisal_page_versions_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_page_versions
    ADD CONSTRAINT appraisal_page_versions_pkey PRIMARY KEY (version_id);


--
-- TOC entry 3828 (class 2606 OID 524499)
-- Name: appraisal_pages appraisal_pages_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_pages
    ADD CONSTRAINT appraisal_pages_pkey PRIMARY KEY (page_id);


--
-- TOC entry 3831 (class 2606 OID 524517)
-- Name: appraisal_sections appraisal_sections_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_sections
    ADD CONSTRAINT appraisal_sections_pkey PRIMARY KEY (section_id);


--
-- TOC entry 3825 (class 2606 OID 524483)
-- Name: appraisal_templates appraisal_templates_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_templates
    ADD CONSTRAINT appraisal_templates_pkey PRIMARY KEY (template_id);


--
-- TOC entry 3839 (class 2606 OID 524554)
-- Name: appraisal_workspace_templates appraisal_workspace_templates_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_workspace_templates
    ADD CONSTRAINT appraisal_workspace_templates_pkey PRIMARY KEY (workspace_id);


--
-- TOC entry 3815 (class 2606 OID 17197)
-- Name: bookmarks bookmarks_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.bookmarks
    ADD CONSTRAINT bookmarks_pkey PRIMARY KEY (bookmark_id);


--
-- TOC entry 3817 (class 2606 OID 17199)
-- Name: bookmarks bookmarks_user_id_turn_id_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.bookmarks
    ADD CONSTRAINT bookmarks_user_id_turn_id_key UNIQUE (user_id, turn_id);


--
-- TOC entry 3809 (class 2606 OID 17171)
-- Name: citation_references citation_references_citation_id_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.citation_references
    ADD CONSTRAINT citation_references_citation_id_key UNIQUE (citation_id);


--
-- TOC entry 3811 (class 2606 OID 17169)
-- Name: citation_references citation_references_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.citation_references
    ADD CONSTRAINT citation_references_pkey PRIMARY KEY (source_id);


--
-- TOC entry 3787 (class 2606 OID 17091)
-- Name: citations citations_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.citations
    ADD CONSTRAINT citations_pkey PRIMARY KEY (citation_id);


--
-- TOC entry 3732 (class 2606 OID 16861)
-- Name: companies companies_cif_code_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.companies
    ADD CONSTRAINT companies_cif_code_key UNIQUE (cif_code);


--
-- TOC entry 3734 (class 2606 OID 16857)
-- Name: companies companies_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.companies
    ADD CONSTRAINT companies_pkey PRIMARY KEY (company_id);


--
-- TOC entry 3736 (class 2606 OID 16859)
-- Name: companies companies_tax_code_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.companies
    ADD CONSTRAINT companies_tax_code_key UNIQUE (tax_code);


--
-- TOC entry 3775 (class 2606 OID 17034)
-- Name: conversation_threads conversation_threads_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.conversation_threads
    ADD CONSTRAINT conversation_threads_pkey PRIMARY KEY (thread_id);


--
-- TOC entry 3738 (class 2606 OID 16875)
-- Name: credit_applications credit_applications_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.credit_applications
    ADD CONSTRAINT credit_applications_pkey PRIMARY KEY (application_id);


--
-- TOC entry 3804 (class 2606 OID 17155)
-- Name: document_chunks document_chunks_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT document_chunks_pkey PRIMARY KEY (chunk_id);


--
-- TOC entry 3750 (class 2606 OID 16937)
-- Name: document_contents document_contents_content_hash_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.document_contents
    ADD CONSTRAINT document_contents_content_hash_key UNIQUE (content_hash);


--
-- TOC entry 3752 (class 2606 OID 16935)
-- Name: document_contents document_contents_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.document_contents
    ADD CONSTRAINT document_contents_pkey PRIMARY KEY (content_id);


--
-- TOC entry 3784 (class 2606 OID 17077)
-- Name: evidences evidences_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.evidences
    ADD CONSTRAINT evidences_pkey PRIMARY KEY (evidence_id);


--
-- TOC entry 3794 (class 2606 OID 17119)
-- Name: external_query_records external_query_records_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.external_query_records
    ADD CONSTRAINT external_query_records_pkey PRIMARY KEY (record_id);


--
-- TOC entry 3790 (class 2606 OID 17106)
-- Name: external_source_systems external_source_systems_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.external_source_systems
    ADD CONSTRAINT external_source_systems_pkey PRIMARY KEY (external_source_system_id);


--
-- TOC entry 3792 (class 2606 OID 17108)
-- Name: external_source_systems external_source_systems_system_code_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.external_source_systems
    ADD CONSTRAINT external_source_systems_system_code_key UNIQUE (system_code);


--
-- TOC entry 3820 (class 2606 OID 17220)
-- Name: feedbacks feedbacks_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.feedbacks
    ADD CONSTRAINT feedbacks_pkey PRIMARY KEY (feedback_id);


--
-- TOC entry 3822 (class 2606 OID 17222)
-- Name: feedbacks feedbacks_user_id_turn_id_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.feedbacks
    ADD CONSTRAINT feedbacks_user_id_turn_id_key UNIQUE (user_id, turn_id);


--
-- TOC entry 3780 (class 2606 OID 17052)
-- Name: interaction_turns interaction_turns_investigation_run_id_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.interaction_turns
    ADD CONSTRAINT interaction_turns_investigation_run_id_key UNIQUE (investigation_run_id);


--
-- TOC entry 3782 (class 2606 OID 17050)
-- Name: interaction_turns interaction_turns_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.interaction_turns
    ADD CONSTRAINT interaction_turns_pkey PRIMARY KEY (turn_id);


--
-- TOC entry 3773 (class 2606 OID 17024)
-- Name: investigation_runs investigation_runs_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.investigation_runs
    ADD CONSTRAINT investigation_runs_pkey PRIMARY KEY (run_id);


--
-- TOC entry 3763 (class 2606 OID 16975)
-- Name: knowledge_categories knowledge_categories_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.knowledge_categories
    ADD CONSTRAINT knowledge_categories_pkey PRIMARY KEY (knowledge_category_id);


--
-- TOC entry 3769 (class 2606 OID 17000)
-- Name: knowledge_document_versions knowledge_document_versions_knowledge_document_id_version_n_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.knowledge_document_versions
    ADD CONSTRAINT knowledge_document_versions_knowledge_document_id_version_n_key UNIQUE (knowledge_document_id, version_number);


--
-- TOC entry 3771 (class 2606 OID 16998)
-- Name: knowledge_document_versions knowledge_document_versions_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.knowledge_document_versions
    ADD CONSTRAINT knowledge_document_versions_pkey PRIMARY KEY (version_id);


--
-- TOC entry 3766 (class 2606 OID 16981)
-- Name: knowledge_documents knowledge_documents_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.knowledge_documents
    ADD CONSTRAINT knowledge_documents_pkey PRIMARY KEY (doc_id);


--
-- TOC entry 3757 (class 2606 OID 16948)
-- Name: source_documents source_documents_application_id_source_url_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.source_documents
    ADD CONSTRAINT source_documents_application_id_source_url_key UNIQUE (application_id, source_url);


--
-- TOC entry 3759 (class 2606 OID 16946)
-- Name: source_documents source_documents_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.source_documents
    ADD CONSTRAINT source_documents_pkey PRIMARY KEY (doc_id);


--
-- TOC entry 3761 (class 2606 OID 16950)
-- Name: source_documents source_documents_workspace_id_content_id_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.source_documents
    ADD CONSTRAINT source_documents_workspace_id_content_id_key UNIQUE (workspace_id, content_id);


--
-- TOC entry 3860 (class 2606 OID 755817)
-- Name: turn_metrics turn_metrics_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.turn_metrics
    ADD CONSTRAINT turn_metrics_pkey PRIMARY KEY (turn_id);


--
-- TOC entry 3726 (class 2606 OID 16848)
-- Name: users users_email_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_email_key UNIQUE (email);


--
-- TOC entry 3728 (class 2606 OID 16844)
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (user_id);


--
-- TOC entry 3730 (class 2606 OID 16846)
-- Name: users users_username_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_username_key UNIQUE (username);


--
-- TOC entry 3748 (class 2606 OID 16905)
-- Name: workspace_assignments workspace_assignments_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.workspace_assignments
    ADD CONSTRAINT workspace_assignments_pkey PRIMARY KEY (assignment_id);


--
-- TOC entry 3741 (class 2606 OID 16891)
-- Name: workspaces workspaces_credit_application_id_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.workspaces
    ADD CONSTRAINT workspaces_credit_application_id_key UNIQUE (credit_application_id);


--
-- TOC entry 3743 (class 2606 OID 16889)
-- Name: workspaces workspaces_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.workspaces
    ADD CONSTRAINT workspaces_pkey PRIMARY KEY (workspace_id);


--
-- TOC entry 3853 (class 1259 OID 524722)
-- Name: idx_appraisal_block_events_field; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_appraisal_block_events_field ON public.appraisal_block_events USING btree (workspace_id, field_id, created_at DESC) WHERE (field_id IS NOT NULL);


--
-- TOC entry 3854 (class 1259 OID 524726)
-- Name: idx_appraisal_block_events_generation; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_appraisal_block_events_generation ON public.appraisal_block_events USING btree (generation_id) WHERE (generation_id IS NOT NULL);


--
-- TOC entry 3855 (class 1259 OID 524720)
-- Name: idx_appraisal_block_events_page; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_appraisal_block_events_page ON public.appraisal_block_events USING btree (workspace_id, page_id, created_at DESC);


--
-- TOC entry 3847 (class 1259 OID 524638)
-- Name: idx_appraisal_field_values_generation; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_appraisal_field_values_generation ON public.appraisal_field_values USING btree (generation_id);


--
-- TOC entry 3835 (class 1259 OID 524546)
-- Name: idx_appraisal_fields_section; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_appraisal_fields_section ON public.appraisal_fields USING btree (section_id, "position");


--
-- TOC entry 3844 (class 1259 OID 524603)
-- Name: idx_appraisal_generations_ws_section; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_appraisal_generations_ws_section ON public.appraisal_generations USING btree (workspace_id, section_id, created_at DESC);


--
-- TOC entry 3829 (class 1259 OID 524505)
-- Name: idx_appraisal_pages_template; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_appraisal_pages_template ON public.appraisal_pages USING btree (template_id, "position");


--
-- TOC entry 3832 (class 1259 OID 524523)
-- Name: idx_appraisal_sections_page; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_appraisal_sections_page ON public.appraisal_sections USING btree (page_id, "position");


--
-- TOC entry 3818 (class 1259 OID 17210)
-- Name: idx_bookmarks_turn; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_bookmarks_turn ON public.bookmarks USING btree (turn_id);


--
-- TOC entry 3805 (class 1259 OID 17161)
-- Name: idx_chunks_content; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_chunks_content ON public.document_chunks USING btree (content_id);


--
-- TOC entry 3806 (class 1259 OID 524471)
-- Name: idx_chunks_current; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_chunks_current ON public.document_chunks USING btree (content_id, page_number, paragraph_index) WHERE (superseded_at IS NULL);


--
-- TOC entry 3807 (class 1259 OID 17162)
-- Name: idx_chunks_embedding; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_chunks_embedding ON public.document_chunks USING hnsw (embedding public.vector_cosine_ops);


--
-- TOC entry 3788 (class 1259 OID 17097)
-- Name: idx_citations_evidence; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_citations_evidence ON public.citations USING btree (evidence_id);


--
-- TOC entry 3812 (class 1259 OID 17187)
-- Name: idx_cr_chunk; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_cr_chunk ON public.citation_references USING btree (document_chunk_id);


--
-- TOC entry 3813 (class 1259 OID 17188)
-- Name: idx_cr_record; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_cr_record ON public.citation_references USING btree (external_query_record_id);


--
-- TOC entry 3739 (class 1259 OID 16881)
-- Name: idx_credit_applications_company; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_credit_applications_company ON public.credit_applications USING btree (company_id);


--
-- TOC entry 3795 (class 1259 OID 17143)
-- Name: idx_eqr_run; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_eqr_run ON public.external_query_records USING btree (run_id);


--
-- TOC entry 3796 (class 1259 OID 17141)
-- Name: idx_eqr_source; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_eqr_source ON public.external_query_records USING btree (external_source_system_id);


--
-- TOC entry 3797 (class 1259 OID 17142)
-- Name: idx_eqr_user; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_eqr_user ON public.external_query_records USING btree (user_id);


--
-- TOC entry 3798 (class 1259 OID 17140)
-- Name: idx_eqr_workspace; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_eqr_workspace ON public.external_query_records USING btree (workspace_id);


--
-- TOC entry 3785 (class 1259 OID 17083)
-- Name: idx_evidences_run; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_evidences_run ON public.evidences USING btree (run_id);


--
-- TOC entry 3823 (class 1259 OID 17233)
-- Name: idx_feedbacks_turn; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_feedbacks_turn ON public.feedbacks USING btree (turn_id);


--
-- TOC entry 3767 (class 1259 OID 17011)
-- Name: idx_kdv_content; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_kdv_content ON public.knowledge_document_versions USING btree (content_id);


--
-- TOC entry 3764 (class 1259 OID 16987)
-- Name: idx_knowledge_documents_category; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_knowledge_documents_category ON public.knowledge_documents USING btree (knowledge_category_id);


--
-- TOC entry 3753 (class 1259 OID 16966)
-- Name: idx_source_documents_application; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_source_documents_application ON public.source_documents USING btree (application_id);


--
-- TOC entry 3754 (class 1259 OID 16968)
-- Name: idx_source_documents_content; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_source_documents_content ON public.source_documents USING btree (content_id);


--
-- TOC entry 3755 (class 1259 OID 16967)
-- Name: idx_source_documents_workspace; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_source_documents_workspace ON public.source_documents USING btree (workspace_id);


--
-- TOC entry 3776 (class 1259 OID 17040)
-- Name: idx_threads_workspace; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_threads_workspace ON public.conversation_threads USING btree (workspace_id);


--
-- TOC entry 3777 (class 1259 OID 17068)
-- Name: idx_turns_thread; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_turns_thread ON public.interaction_turns USING btree (thread_id, created_at);


--
-- TOC entry 3778 (class 1259 OID 17069)
-- Name: idx_turns_user; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_turns_user ON public.interaction_turns USING btree (user_id);


--
-- TOC entry 3744 (class 1259 OID 16923)
-- Name: idx_wa_admin; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_wa_admin ON public.workspace_assignments USING btree (admin_id);


--
-- TOC entry 3745 (class 1259 OID 16922)
-- Name: idx_wa_analyst; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_wa_analyst ON public.workspace_assignments USING btree (analyst_id);


--
-- TOC entry 3746 (class 1259 OID 16921)
-- Name: idx_wa_workspace; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_wa_workspace ON public.workspace_assignments USING btree (workspace_id);


--
-- TOC entry 3799 (class 1259 OID 155066)
-- Name: ix_eqr_queried_at; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX ix_eqr_queried_at ON public.external_query_records USING btree (queried_at DESC);


--
-- TOC entry 3800 (class 1259 OID 155069)
-- Name: ix_eqr_run; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX ix_eqr_run ON public.external_query_records USING btree (run_id) WHERE (run_id IS NOT NULL);


--
-- TOC entry 3801 (class 1259 OID 155068)
-- Name: ix_eqr_user_queried; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX ix_eqr_user_queried ON public.external_query_records USING btree (user_id, queried_at DESC) WHERE (user_id IS NOT NULL);


--
-- TOC entry 3802 (class 1259 OID 155067)
-- Name: ix_eqr_ws_queried; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX ix_eqr_ws_queried ON public.external_query_records USING btree (workspace_id, queried_at DESC);


--
-- TOC entry 3856 (class 1259 OID 755828)
-- Name: ix_turn_metrics_created; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX ix_turn_metrics_created ON public.turn_metrics USING btree (created_at DESC);


--
-- TOC entry 3857 (class 1259 OID 755829)
-- Name: ix_turn_metrics_model_created; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX ix_turn_metrics_model_created ON public.turn_metrics USING btree (model_name, created_at DESC);


--
-- TOC entry 3858 (class 1259 OID 755830)
-- Name: ix_turn_metrics_origin_created; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX ix_turn_metrics_origin_created ON public.turn_metrics USING btree (origin, created_at DESC);


--
-- TOC entry 3836 (class 1259 OID 524547)
-- Name: uq_appraisal_fields_section_code; Type: INDEX; Schema: public; Owner: credit
--

CREATE UNIQUE INDEX uq_appraisal_fields_section_code ON public.appraisal_fields USING btree (section_id, code) WHERE (deleted_at IS NULL);


--
-- TOC entry 3837 (class 1259 OID 524548)
-- Name: uq_appraisal_fields_section_commentary; Type: INDEX; Schema: public; Owner: credit
--

CREATE UNIQUE INDEX uq_appraisal_fields_section_commentary ON public.appraisal_fields USING btree (section_id) WHERE ((source_type)::text = 'COMMENTARY'::text);


--
-- TOC entry 3850 (class 1259 OID 524671)
-- Name: uq_appraisal_page_versions_no; Type: INDEX; Schema: public; Owner: credit
--

CREATE UNIQUE INDEX uq_appraisal_page_versions_no ON public.appraisal_page_versions USING btree (workspace_id, page_id, version_no);


--
-- TOC entry 3826 (class 1259 OID 524489)
-- Name: uq_appraisal_templates_active; Type: INDEX; Schema: public; Owner: credit
--

CREATE UNIQUE INDEX uq_appraisal_templates_active ON public.appraisal_templates USING btree (is_active) WHERE is_active;


--
-- TOC entry 3724 (class 1259 OID 755805)
-- Name: uq_users_external_identity; Type: INDEX; Schema: public; Owner: credit
--

CREATE UNIQUE INDEX uq_users_external_identity ON public.users USING btree (external_tenant_id, external_object_id) WHERE (external_object_id IS NOT NULL);


--
-- TOC entry 3927 (class 2620 OID 524743)
-- Name: appraisal_block_events trg_appraisal_block_events_append_only; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_appraisal_block_events_append_only BEFORE DELETE OR UPDATE ON public.appraisal_block_events FOR EACH ROW EXECUTE FUNCTION public.forbid_modification();


--
-- TOC entry 3928 (class 2620 OID 524744)
-- Name: appraisal_block_events trg_appraisal_block_events_no_truncate; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_appraisal_block_events_no_truncate BEFORE TRUNCATE ON public.appraisal_block_events FOR EACH STATEMENT EXECUTE FUNCTION public.forbid_modification();


--
-- TOC entry 3923 (class 2620 OID 524735)
-- Name: appraisal_field_values trg_appraisal_field_values_append_only; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_appraisal_field_values_append_only BEFORE DELETE OR UPDATE ON public.appraisal_field_values FOR EACH ROW EXECUTE FUNCTION public.forbid_modification();


--
-- TOC entry 3924 (class 2620 OID 524736)
-- Name: appraisal_field_values trg_appraisal_field_values_no_truncate; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_appraisal_field_values_no_truncate BEFORE TRUNCATE ON public.appraisal_field_values FOR EACH STATEMENT EXECUTE FUNCTION public.forbid_modification();


--
-- TOC entry 3920 (class 2620 OID 524732)
-- Name: appraisal_fields trg_appraisal_fields_updated_at; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_appraisal_fields_updated_at BEFORE UPDATE ON public.appraisal_fields FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


--
-- TOC entry 3921 (class 2620 OID 524733)
-- Name: appraisal_generations trg_appraisal_generations_append_only; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_appraisal_generations_append_only BEFORE DELETE OR UPDATE ON public.appraisal_generations FOR EACH ROW EXECUTE FUNCTION public.forbid_modification();


--
-- TOC entry 3922 (class 2620 OID 524734)
-- Name: appraisal_generations trg_appraisal_generations_no_truncate; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_appraisal_generations_no_truncate BEFORE TRUNCATE ON public.appraisal_generations FOR EACH STATEMENT EXECUTE FUNCTION public.forbid_modification();


--
-- TOC entry 3925 (class 2620 OID 524738)
-- Name: appraisal_page_versions trg_appraisal_page_versions_append_only; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_appraisal_page_versions_append_only BEFORE DELETE OR UPDATE ON public.appraisal_page_versions FOR EACH ROW EXECUTE FUNCTION public.forbid_modification();


--
-- TOC entry 3926 (class 2620 OID 524742)
-- Name: appraisal_page_versions trg_appraisal_page_versions_no_truncate; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_appraisal_page_versions_no_truncate BEFORE TRUNCATE ON public.appraisal_page_versions FOR EACH STATEMENT EXECUTE FUNCTION public.forbid_modification();


--
-- TOC entry 3918 (class 2620 OID 524730)
-- Name: appraisal_pages trg_appraisal_pages_updated_at; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_appraisal_pages_updated_at BEFORE UPDATE ON public.appraisal_pages FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


--
-- TOC entry 3919 (class 2620 OID 524731)
-- Name: appraisal_sections trg_appraisal_sections_updated_at; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_appraisal_sections_updated_at BEFORE UPDATE ON public.appraisal_sections FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


--
-- TOC entry 3917 (class 2620 OID 524729)
-- Name: appraisal_templates trg_appraisal_templates_updated_at; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_appraisal_templates_updated_at BEFORE UPDATE ON public.appraisal_templates FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


--
-- TOC entry 3914 (class 2620 OID 17235)
-- Name: conversation_threads trg_conversation_threads_updated_at; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_conversation_threads_updated_at BEFORE UPDATE ON public.conversation_threads FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


--
-- TOC entry 3915 (class 2620 OID 17237)
-- Name: external_query_records trg_eqr_append_only; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_eqr_append_only BEFORE DELETE OR UPDATE ON public.external_query_records FOR EACH ROW EXECUTE FUNCTION public.forbid_modification();


--
-- TOC entry 3916 (class 2620 OID 524435)
-- Name: external_query_records trg_eqr_no_truncate; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_eqr_no_truncate BEFORE TRUNCATE ON public.external_query_records FOR EACH STATEMENT EXECUTE FUNCTION public.forbid_modification();


--
-- TOC entry 3906 (class 2606 OID 524700)
-- Name: appraisal_block_events appraisal_block_events_field_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_block_events
    ADD CONSTRAINT appraisal_block_events_field_id_fkey FOREIGN KEY (field_id) REFERENCES public.appraisal_fields(field_id);


--
-- TOC entry 3907 (class 2606 OID 524710)
-- Name: appraisal_block_events appraisal_block_events_generation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_block_events
    ADD CONSTRAINT appraisal_block_events_generation_id_fkey FOREIGN KEY (generation_id) REFERENCES public.appraisal_generations(generation_id);


--
-- TOC entry 3908 (class 2606 OID 524695)
-- Name: appraisal_block_events appraisal_block_events_page_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_block_events
    ADD CONSTRAINT appraisal_block_events_page_id_fkey FOREIGN KEY (page_id) REFERENCES public.appraisal_pages(page_id);


--
-- TOC entry 3909 (class 2606 OID 524715)
-- Name: appraisal_block_events appraisal_block_events_page_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_block_events
    ADD CONSTRAINT appraisal_block_events_page_version_id_fkey FOREIGN KEY (page_version_id) REFERENCES public.appraisal_page_versions(version_id);


--
-- TOC entry 3910 (class 2606 OID 524705)
-- Name: appraisal_block_events appraisal_block_events_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_block_events
    ADD CONSTRAINT appraisal_block_events_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id);


--
-- TOC entry 3911 (class 2606 OID 524690)
-- Name: appraisal_block_events appraisal_block_events_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_block_events
    ADD CONSTRAINT appraisal_block_events_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(workspace_id);


--
-- TOC entry 3900 (class 2606 OID 524632)
-- Name: appraisal_field_values appraisal_field_values_evidence_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_field_values
    ADD CONSTRAINT appraisal_field_values_evidence_id_fkey FOREIGN KEY (evidence_id) REFERENCES public.evidences(evidence_id);


--
-- TOC entry 3901 (class 2606 OID 524627)
-- Name: appraisal_field_values appraisal_field_values_field_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_field_values
    ADD CONSTRAINT appraisal_field_values_field_id_fkey FOREIGN KEY (field_id) REFERENCES public.appraisal_fields(field_id);


--
-- TOC entry 3902 (class 2606 OID 524622)
-- Name: appraisal_field_values appraisal_field_values_generation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_field_values
    ADD CONSTRAINT appraisal_field_values_generation_id_fkey FOREIGN KEY (generation_id) REFERENCES public.appraisal_generations(generation_id);


--
-- TOC entry 3893 (class 2606 OID 524541)
-- Name: appraisal_fields appraisal_fields_section_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_fields
    ADD CONSTRAINT appraisal_fields_section_id_fkey FOREIGN KEY (section_id) REFERENCES public.appraisal_sections(section_id) ON DELETE CASCADE;


--
-- TOC entry 3896 (class 2606 OID 524597)
-- Name: appraisal_generations appraisal_generations_requested_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_generations
    ADD CONSTRAINT appraisal_generations_requested_by_fkey FOREIGN KEY (requested_by) REFERENCES public.users(user_id);


--
-- TOC entry 3897 (class 2606 OID 524587)
-- Name: appraisal_generations appraisal_generations_section_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_generations
    ADD CONSTRAINT appraisal_generations_section_id_fkey FOREIGN KEY (section_id) REFERENCES public.appraisal_sections(section_id);


--
-- TOC entry 3898 (class 2606 OID 524592)
-- Name: appraisal_generations appraisal_generations_turn_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_generations
    ADD CONSTRAINT appraisal_generations_turn_id_fkey FOREIGN KEY (turn_id) REFERENCES public.interaction_turns(turn_id);


--
-- TOC entry 3899 (class 2606 OID 524582)
-- Name: appraisal_generations appraisal_generations_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_generations
    ADD CONSTRAINT appraisal_generations_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(workspace_id);


--
-- TOC entry 3903 (class 2606 OID 524660)
-- Name: appraisal_page_versions appraisal_page_versions_page_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_page_versions
    ADD CONSTRAINT appraisal_page_versions_page_id_fkey FOREIGN KEY (page_id) REFERENCES public.appraisal_pages(page_id);


--
-- TOC entry 3904 (class 2606 OID 524665)
-- Name: appraisal_page_versions appraisal_page_versions_saved_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_page_versions
    ADD CONSTRAINT appraisal_page_versions_saved_by_fkey FOREIGN KEY (saved_by) REFERENCES public.users(user_id);


--
-- TOC entry 3905 (class 2606 OID 524655)
-- Name: appraisal_page_versions appraisal_page_versions_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_page_versions
    ADD CONSTRAINT appraisal_page_versions_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(workspace_id);


--
-- TOC entry 3891 (class 2606 OID 524500)
-- Name: appraisal_pages appraisal_pages_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_pages
    ADD CONSTRAINT appraisal_pages_template_id_fkey FOREIGN KEY (template_id) REFERENCES public.appraisal_templates(template_id) ON DELETE CASCADE;


--
-- TOC entry 3892 (class 2606 OID 524518)
-- Name: appraisal_sections appraisal_sections_page_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_sections
    ADD CONSTRAINT appraisal_sections_page_id_fkey FOREIGN KEY (page_id) REFERENCES public.appraisal_pages(page_id) ON DELETE CASCADE;


--
-- TOC entry 3890 (class 2606 OID 524484)
-- Name: appraisal_templates appraisal_templates_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_templates
    ADD CONSTRAINT appraisal_templates_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(user_id);


--
-- TOC entry 3894 (class 2606 OID 524560)
-- Name: appraisal_workspace_templates appraisal_workspace_templates_template_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_workspace_templates
    ADD CONSTRAINT appraisal_workspace_templates_template_id_fkey FOREIGN KEY (template_id) REFERENCES public.appraisal_templates(template_id);


--
-- TOC entry 3895 (class 2606 OID 524555)
-- Name: appraisal_workspace_templates appraisal_workspace_templates_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.appraisal_workspace_templates
    ADD CONSTRAINT appraisal_workspace_templates_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(workspace_id);


--
-- TOC entry 3886 (class 2606 OID 17205)
-- Name: bookmarks bookmarks_turn_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.bookmarks
    ADD CONSTRAINT bookmarks_turn_id_fkey FOREIGN KEY (turn_id) REFERENCES public.interaction_turns(turn_id) ON DELETE CASCADE;


--
-- TOC entry 3887 (class 2606 OID 17200)
-- Name: bookmarks bookmarks_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.bookmarks
    ADD CONSTRAINT bookmarks_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id);


--
-- TOC entry 3883 (class 2606 OID 17172)
-- Name: citation_references citation_references_citation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.citation_references
    ADD CONSTRAINT citation_references_citation_id_fkey FOREIGN KEY (citation_id) REFERENCES public.citations(citation_id) ON DELETE CASCADE;


--
-- TOC entry 3884 (class 2606 OID 17177)
-- Name: citation_references citation_references_document_chunk_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.citation_references
    ADD CONSTRAINT citation_references_document_chunk_id_fkey FOREIGN KEY (document_chunk_id) REFERENCES public.document_chunks(chunk_id);


--
-- TOC entry 3885 (class 2606 OID 17182)
-- Name: citation_references citation_references_external_query_record_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.citation_references
    ADD CONSTRAINT citation_references_external_query_record_id_fkey FOREIGN KEY (external_query_record_id) REFERENCES public.external_query_records(record_id);


--
-- TOC entry 3877 (class 2606 OID 17092)
-- Name: citations citations_evidence_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.citations
    ADD CONSTRAINT citations_evidence_id_fkey FOREIGN KEY (evidence_id) REFERENCES public.evidences(evidence_id) ON DELETE CASCADE;


--
-- TOC entry 3872 (class 2606 OID 17035)
-- Name: conversation_threads conversation_threads_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.conversation_threads
    ADD CONSTRAINT conversation_threads_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE;


--
-- TOC entry 3861 (class 2606 OID 16876)
-- Name: credit_applications credit_applications_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.credit_applications
    ADD CONSTRAINT credit_applications_company_id_fkey FOREIGN KEY (company_id) REFERENCES public.companies(company_id);


--
-- TOC entry 3882 (class 2606 OID 17156)
-- Name: document_chunks document_chunks_content_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT document_chunks_content_id_fkey FOREIGN KEY (content_id) REFERENCES public.document_contents(content_id) ON DELETE CASCADE;


--
-- TOC entry 3876 (class 2606 OID 17078)
-- Name: evidences evidences_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.evidences
    ADD CONSTRAINT evidences_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.investigation_runs(run_id) ON DELETE CASCADE;


--
-- TOC entry 3878 (class 2606 OID 17125)
-- Name: external_query_records external_query_records_external_source_system_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.external_query_records
    ADD CONSTRAINT external_query_records_external_source_system_id_fkey FOREIGN KEY (external_source_system_id) REFERENCES public.external_source_systems(external_source_system_id);


--
-- TOC entry 3879 (class 2606 OID 17135)
-- Name: external_query_records external_query_records_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.external_query_records
    ADD CONSTRAINT external_query_records_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.investigation_runs(run_id) ON DELETE CASCADE;


--
-- TOC entry 3880 (class 2606 OID 17130)
-- Name: external_query_records external_query_records_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.external_query_records
    ADD CONSTRAINT external_query_records_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id);


--
-- TOC entry 3881 (class 2606 OID 17120)
-- Name: external_query_records external_query_records_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.external_query_records
    ADD CONSTRAINT external_query_records_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE;


--
-- TOC entry 3888 (class 2606 OID 17228)
-- Name: feedbacks feedbacks_turn_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.feedbacks
    ADD CONSTRAINT feedbacks_turn_id_fkey FOREIGN KEY (turn_id) REFERENCES public.interaction_turns(turn_id) ON DELETE CASCADE;


--
-- TOC entry 3889 (class 2606 OID 17223)
-- Name: feedbacks feedbacks_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.feedbacks
    ADD CONSTRAINT feedbacks_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id);


--
-- TOC entry 3873 (class 2606 OID 17063)
-- Name: interaction_turns interaction_turns_investigation_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.interaction_turns
    ADD CONSTRAINT interaction_turns_investigation_run_id_fkey FOREIGN KEY (investigation_run_id) REFERENCES public.investigation_runs(run_id);


--
-- TOC entry 3874 (class 2606 OID 17053)
-- Name: interaction_turns interaction_turns_thread_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.interaction_turns
    ADD CONSTRAINT interaction_turns_thread_id_fkey FOREIGN KEY (thread_id) REFERENCES public.conversation_threads(thread_id) ON DELETE CASCADE;


--
-- TOC entry 3875 (class 2606 OID 17058)
-- Name: interaction_turns interaction_turns_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.interaction_turns
    ADD CONSTRAINT interaction_turns_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id);


--
-- TOC entry 3870 (class 2606 OID 17006)
-- Name: knowledge_document_versions knowledge_document_versions_content_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.knowledge_document_versions
    ADD CONSTRAINT knowledge_document_versions_content_id_fkey FOREIGN KEY (content_id) REFERENCES public.document_contents(content_id);


--
-- TOC entry 3871 (class 2606 OID 17001)
-- Name: knowledge_document_versions knowledge_document_versions_knowledge_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.knowledge_document_versions
    ADD CONSTRAINT knowledge_document_versions_knowledge_document_id_fkey FOREIGN KEY (knowledge_document_id) REFERENCES public.knowledge_documents(doc_id);


--
-- TOC entry 3869 (class 2606 OID 16982)
-- Name: knowledge_documents knowledge_documents_knowledge_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.knowledge_documents
    ADD CONSTRAINT knowledge_documents_knowledge_category_id_fkey FOREIGN KEY (knowledge_category_id) REFERENCES public.knowledge_categories(knowledge_category_id);


--
-- TOC entry 3866 (class 2606 OID 16951)
-- Name: source_documents source_documents_application_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.source_documents
    ADD CONSTRAINT source_documents_application_id_fkey FOREIGN KEY (application_id) REFERENCES public.credit_applications(application_id);


--
-- TOC entry 3867 (class 2606 OID 16961)
-- Name: source_documents source_documents_content_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.source_documents
    ADD CONSTRAINT source_documents_content_id_fkey FOREIGN KEY (content_id) REFERENCES public.document_contents(content_id);


--
-- TOC entry 3868 (class 2606 OID 16956)
-- Name: source_documents source_documents_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.source_documents
    ADD CONSTRAINT source_documents_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(workspace_id);


--
-- TOC entry 3912 (class 2606 OID 755823)
-- Name: turn_metrics turn_metrics_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.turn_metrics
    ADD CONSTRAINT turn_metrics_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.investigation_runs(run_id) ON DELETE SET NULL;


--
-- TOC entry 3913 (class 2606 OID 755818)
-- Name: turn_metrics turn_metrics_turn_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.turn_metrics
    ADD CONSTRAINT turn_metrics_turn_id_fkey FOREIGN KEY (turn_id) REFERENCES public.interaction_turns(turn_id) ON DELETE CASCADE;


--
-- TOC entry 3863 (class 2606 OID 16911)
-- Name: workspace_assignments workspace_assignments_admin_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.workspace_assignments
    ADD CONSTRAINT workspace_assignments_admin_id_fkey FOREIGN KEY (admin_id) REFERENCES public.users(user_id);


--
-- TOC entry 3864 (class 2606 OID 16916)
-- Name: workspace_assignments workspace_assignments_analyst_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.workspace_assignments
    ADD CONSTRAINT workspace_assignments_analyst_id_fkey FOREIGN KEY (analyst_id) REFERENCES public.users(user_id);


--
-- TOC entry 3865 (class 2606 OID 16906)
-- Name: workspace_assignments workspace_assignments_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.workspace_assignments
    ADD CONSTRAINT workspace_assignments_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(workspace_id);


--
-- TOC entry 3862 (class 2606 OID 16892)
-- Name: workspaces workspaces_credit_application_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.workspaces
    ADD CONSTRAINT workspaces_credit_application_id_fkey FOREIGN KEY (credit_application_id) REFERENCES public.credit_applications(application_id);


-- Completed on 2026-12-10 09:56:45

--
-- PostgreSQL database dump complete
--

\unrestrict 8RZ9R6OOOGuj06slXhlYxf0rMkcqbE7I8jD4VH3edaGtUwMyASd93fnugMXaqsS

