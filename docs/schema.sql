--
-- PostgreSQL database dump
--

\restrict ovitOTiWNxdkGd5dbukSfXuny12jJUB5oJQVpi33YasdO5SQGeXs7AxplIhyYB4

-- Dumped from database version 16.15 (Debian 16.15-1.pgdg12+2)
-- Dumped by pg_dump version 17.9

-- Started on 2026-11-22 09:11:43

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
-- TOC entry 3902 (class 0 OID 0)
-- Dependencies: 5
-- Name: SCHEMA public; Type: COMMENT; Schema: -; Owner: pg_database_owner
--

COMMENT ON SCHEMA public IS 'standard public schema';


--
-- TOC entry 993 (class 1247 OID 16730)
-- Name: application_status; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.application_status AS ENUM (
    'ONBOARDED',
    'IN_PROCESSING',
    'CLOSED'
);


ALTER TYPE public.application_status OWNER TO credit;

--
-- TOC entry 1008 (class 1247 OID 16772)
-- Name: assignment_status; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.assignment_status AS ENUM (
    'ASSIGNED',
    'REVOKED',
    'SUSPENDED'
);


ALTER TYPE public.assignment_status OWNER TO credit;

--
-- TOC entry 1002 (class 1247 OID 16756)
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
-- TOC entry 1020 (class 1247 OID 16814)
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
-- TOC entry 996 (class 1247 OID 16738)
-- Name: rating_enum; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.rating_enum AS ENUM (
    'GOOD',
    'BAD'
);


ALTER TYPE public.rating_enum OWNER TO credit;

--
-- TOC entry 1014 (class 1247 OID 16788)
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
-- TOC entry 1011 (class 1247 OID 16780)
-- Name: source_system_status; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.source_system_status AS ENUM (
    'HEALTHY',
    'UNAVAILABLE',
    'MAINTENANCE'
);


ALTER TYPE public.source_system_status OWNER TO credit;

--
-- TOC entry 1017 (class 1247 OID 16798)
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
-- TOC entry 999 (class 1247 OID 16744)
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
-- TOC entry 1005 (class 1247 OID 16766)
-- Name: user_role; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.user_role AS ENUM (
    'ADMIN',
    'ANALYST'
);


ALTER TYPE public.user_role OWNER TO credit;

--
-- TOC entry 990 (class 1247 OID 16723)
-- Name: workspace_status; Type: TYPE; Schema: public; Owner: credit
--

CREATE TYPE public.workspace_status AS ENUM (
    'CREATED',
    'READY',
    'CLOSED'
);


ALTER TYPE public.workspace_status OWNER TO credit;

--
-- TOC entry 337 (class 1255 OID 17236)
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
-- TOC entry 339 (class 1255 OID 17234)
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
    created_at timestamp with time zone DEFAULT now() NOT NULL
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
-- TOC entry 3628 (class 2606 OID 16393)
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- TOC entry 3714 (class 2606 OID 17197)
-- Name: bookmarks bookmarks_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.bookmarks
    ADD CONSTRAINT bookmarks_pkey PRIMARY KEY (bookmark_id);


--
-- TOC entry 3716 (class 2606 OID 17199)
-- Name: bookmarks bookmarks_user_id_turn_id_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.bookmarks
    ADD CONSTRAINT bookmarks_user_id_turn_id_key UNIQUE (user_id, turn_id);


--
-- TOC entry 3708 (class 2606 OID 17171)
-- Name: citation_references citation_references_citation_id_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.citation_references
    ADD CONSTRAINT citation_references_citation_id_key UNIQUE (citation_id);


--
-- TOC entry 3710 (class 2606 OID 17169)
-- Name: citation_references citation_references_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.citation_references
    ADD CONSTRAINT citation_references_pkey PRIMARY KEY (source_id);


--
-- TOC entry 3691 (class 2606 OID 17091)
-- Name: citations citations_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.citations
    ADD CONSTRAINT citations_pkey PRIMARY KEY (citation_id);


--
-- TOC entry 3636 (class 2606 OID 16861)
-- Name: companies companies_cif_code_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.companies
    ADD CONSTRAINT companies_cif_code_key UNIQUE (cif_code);


--
-- TOC entry 3638 (class 2606 OID 16857)
-- Name: companies companies_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.companies
    ADD CONSTRAINT companies_pkey PRIMARY KEY (company_id);


--
-- TOC entry 3640 (class 2606 OID 16859)
-- Name: companies companies_tax_code_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.companies
    ADD CONSTRAINT companies_tax_code_key UNIQUE (tax_code);


--
-- TOC entry 3679 (class 2606 OID 17034)
-- Name: conversation_threads conversation_threads_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.conversation_threads
    ADD CONSTRAINT conversation_threads_pkey PRIMARY KEY (thread_id);


--
-- TOC entry 3642 (class 2606 OID 16875)
-- Name: credit_applications credit_applications_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.credit_applications
    ADD CONSTRAINT credit_applications_pkey PRIMARY KEY (application_id);


--
-- TOC entry 3704 (class 2606 OID 17155)
-- Name: document_chunks document_chunks_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT document_chunks_pkey PRIMARY KEY (chunk_id);


--
-- TOC entry 3654 (class 2606 OID 16937)
-- Name: document_contents document_contents_content_hash_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.document_contents
    ADD CONSTRAINT document_contents_content_hash_key UNIQUE (content_hash);


--
-- TOC entry 3656 (class 2606 OID 16935)
-- Name: document_contents document_contents_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.document_contents
    ADD CONSTRAINT document_contents_pkey PRIMARY KEY (content_id);


--
-- TOC entry 3688 (class 2606 OID 17077)
-- Name: evidences evidences_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.evidences
    ADD CONSTRAINT evidences_pkey PRIMARY KEY (evidence_id);


--
-- TOC entry 3698 (class 2606 OID 17119)
-- Name: external_query_records external_query_records_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.external_query_records
    ADD CONSTRAINT external_query_records_pkey PRIMARY KEY (record_id);


--
-- TOC entry 3694 (class 2606 OID 17106)
-- Name: external_source_systems external_source_systems_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.external_source_systems
    ADD CONSTRAINT external_source_systems_pkey PRIMARY KEY (external_source_system_id);


--
-- TOC entry 3696 (class 2606 OID 17108)
-- Name: external_source_systems external_source_systems_system_code_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.external_source_systems
    ADD CONSTRAINT external_source_systems_system_code_key UNIQUE (system_code);


--
-- TOC entry 3719 (class 2606 OID 17220)
-- Name: feedbacks feedbacks_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.feedbacks
    ADD CONSTRAINT feedbacks_pkey PRIMARY KEY (feedback_id);


--
-- TOC entry 3721 (class 2606 OID 17222)
-- Name: feedbacks feedbacks_user_id_turn_id_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.feedbacks
    ADD CONSTRAINT feedbacks_user_id_turn_id_key UNIQUE (user_id, turn_id);


--
-- TOC entry 3684 (class 2606 OID 17052)
-- Name: interaction_turns interaction_turns_investigation_run_id_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.interaction_turns
    ADD CONSTRAINT interaction_turns_investigation_run_id_key UNIQUE (investigation_run_id);


--
-- TOC entry 3686 (class 2606 OID 17050)
-- Name: interaction_turns interaction_turns_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.interaction_turns
    ADD CONSTRAINT interaction_turns_pkey PRIMARY KEY (turn_id);


--
-- TOC entry 3677 (class 2606 OID 17024)
-- Name: investigation_runs investigation_runs_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.investigation_runs
    ADD CONSTRAINT investigation_runs_pkey PRIMARY KEY (run_id);


--
-- TOC entry 3667 (class 2606 OID 16975)
-- Name: knowledge_categories knowledge_categories_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.knowledge_categories
    ADD CONSTRAINT knowledge_categories_pkey PRIMARY KEY (knowledge_category_id);


--
-- TOC entry 3673 (class 2606 OID 17000)
-- Name: knowledge_document_versions knowledge_document_versions_knowledge_document_id_version_n_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.knowledge_document_versions
    ADD CONSTRAINT knowledge_document_versions_knowledge_document_id_version_n_key UNIQUE (knowledge_document_id, version_number);


--
-- TOC entry 3675 (class 2606 OID 16998)
-- Name: knowledge_document_versions knowledge_document_versions_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.knowledge_document_versions
    ADD CONSTRAINT knowledge_document_versions_pkey PRIMARY KEY (version_id);


--
-- TOC entry 3670 (class 2606 OID 16981)
-- Name: knowledge_documents knowledge_documents_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.knowledge_documents
    ADD CONSTRAINT knowledge_documents_pkey PRIMARY KEY (doc_id);


--
-- TOC entry 3661 (class 2606 OID 16948)
-- Name: source_documents source_documents_application_id_source_url_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.source_documents
    ADD CONSTRAINT source_documents_application_id_source_url_key UNIQUE (application_id, source_url);


--
-- TOC entry 3663 (class 2606 OID 16946)
-- Name: source_documents source_documents_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.source_documents
    ADD CONSTRAINT source_documents_pkey PRIMARY KEY (doc_id);


--
-- TOC entry 3665 (class 2606 OID 16950)
-- Name: source_documents source_documents_workspace_id_content_id_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.source_documents
    ADD CONSTRAINT source_documents_workspace_id_content_id_key UNIQUE (workspace_id, content_id);


--
-- TOC entry 3630 (class 2606 OID 16848)
-- Name: users users_email_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_email_key UNIQUE (email);


--
-- TOC entry 3632 (class 2606 OID 16844)
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (user_id);


--
-- TOC entry 3634 (class 2606 OID 16846)
-- Name: users users_username_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_username_key UNIQUE (username);


--
-- TOC entry 3652 (class 2606 OID 16905)
-- Name: workspace_assignments workspace_assignments_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.workspace_assignments
    ADD CONSTRAINT workspace_assignments_pkey PRIMARY KEY (assignment_id);


--
-- TOC entry 3645 (class 2606 OID 16891)
-- Name: workspaces workspaces_credit_application_id_key; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.workspaces
    ADD CONSTRAINT workspaces_credit_application_id_key UNIQUE (credit_application_id);


--
-- TOC entry 3647 (class 2606 OID 16889)
-- Name: workspaces workspaces_pkey; Type: CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.workspaces
    ADD CONSTRAINT workspaces_pkey PRIMARY KEY (workspace_id);


--
-- TOC entry 3717 (class 1259 OID 17210)
-- Name: idx_bookmarks_turn; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_bookmarks_turn ON public.bookmarks USING btree (turn_id);


--
-- TOC entry 3705 (class 1259 OID 17161)
-- Name: idx_chunks_content; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_chunks_content ON public.document_chunks USING btree (content_id);


--
-- Name: idx_chunks_current; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_chunks_current ON public.document_chunks USING btree (content_id, page_number, paragraph_index) WHERE (superseded_at IS NULL);


--
-- TOC entry 3706 (class 1259 OID 17162)
-- Name: idx_chunks_embedding; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_chunks_embedding ON public.document_chunks USING hnsw (embedding public.vector_cosine_ops);


--
-- TOC entry 3692 (class 1259 OID 17097)
-- Name: idx_citations_evidence; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_citations_evidence ON public.citations USING btree (evidence_id);


--
-- TOC entry 3711 (class 1259 OID 17187)
-- Name: idx_cr_chunk; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_cr_chunk ON public.citation_references USING btree (document_chunk_id);


--
-- TOC entry 3712 (class 1259 OID 17188)
-- Name: idx_cr_record; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_cr_record ON public.citation_references USING btree (external_query_record_id);


--
-- TOC entry 3643 (class 1259 OID 16881)
-- Name: idx_credit_applications_company; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_credit_applications_company ON public.credit_applications USING btree (company_id);


--
-- TOC entry 3699 (class 1259 OID 17143)
-- Name: idx_eqr_run; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_eqr_run ON public.external_query_records USING btree (run_id);


--
-- TOC entry 3700 (class 1259 OID 17141)
-- Name: idx_eqr_source; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_eqr_source ON public.external_query_records USING btree (external_source_system_id);


--
-- TOC entry 3701 (class 1259 OID 17142)
-- Name: idx_eqr_user; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_eqr_user ON public.external_query_records USING btree (user_id);


--
-- TOC entry 3702 (class 1259 OID 17140)
-- Name: idx_eqr_workspace; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_eqr_workspace ON public.external_query_records USING btree (workspace_id);


--
-- TOC entry 3689 (class 1259 OID 17083)
-- Name: idx_evidences_run; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_evidences_run ON public.evidences USING btree (run_id);


--
-- TOC entry 3722 (class 1259 OID 17233)
-- Name: idx_feedbacks_turn; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_feedbacks_turn ON public.feedbacks USING btree (turn_id);


--
-- TOC entry 3671 (class 1259 OID 17011)
-- Name: idx_kdv_content; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_kdv_content ON public.knowledge_document_versions USING btree (content_id);


--
-- TOC entry 3668 (class 1259 OID 16987)
-- Name: idx_knowledge_documents_category; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_knowledge_documents_category ON public.knowledge_documents USING btree (knowledge_category_id);


--
-- TOC entry 3657 (class 1259 OID 16966)
-- Name: idx_source_documents_application; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_source_documents_application ON public.source_documents USING btree (application_id);


--
-- TOC entry 3658 (class 1259 OID 16968)
-- Name: idx_source_documents_content; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_source_documents_content ON public.source_documents USING btree (content_id);


--
-- TOC entry 3659 (class 1259 OID 16967)
-- Name: idx_source_documents_workspace; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_source_documents_workspace ON public.source_documents USING btree (workspace_id);


--
-- TOC entry 3680 (class 1259 OID 17040)
-- Name: idx_threads_workspace; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_threads_workspace ON public.conversation_threads USING btree (workspace_id);


--
-- TOC entry 3681 (class 1259 OID 17068)
-- Name: idx_turns_thread; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_turns_thread ON public.interaction_turns USING btree (thread_id, created_at);


--
-- TOC entry 3682 (class 1259 OID 17069)
-- Name: idx_turns_user; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_turns_user ON public.interaction_turns USING btree (user_id);


--
-- TOC entry 3648 (class 1259 OID 16923)
-- Name: idx_wa_admin; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_wa_admin ON public.workspace_assignments USING btree (admin_id);


--
-- TOC entry 3649 (class 1259 OID 16922)
-- Name: idx_wa_analyst; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_wa_analyst ON public.workspace_assignments USING btree (analyst_id);


--
-- TOC entry 3650 (class 1259 OID 16921)
-- Name: idx_wa_workspace; Type: INDEX; Schema: public; Owner: credit
--

CREATE INDEX idx_wa_workspace ON public.workspace_assignments USING btree (workspace_id);


--
-- TOC entry 3752 (class 2620 OID 17235)
-- Name: conversation_threads trg_conversation_threads_updated_at; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_conversation_threads_updated_at BEFORE UPDATE ON public.conversation_threads FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


--
-- TOC entry 3753 (class 2620 OID 17237)
-- Name: external_query_records trg_eqr_append_only; Type: TRIGGER; Schema: public; Owner: credit
--

CREATE TRIGGER trg_eqr_append_only BEFORE DELETE OR UPDATE ON public.external_query_records FOR EACH ROW EXECUTE FUNCTION public.forbid_modification();


--
-- TOC entry 3748 (class 2606 OID 17205)
-- Name: bookmarks bookmarks_turn_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.bookmarks
    ADD CONSTRAINT bookmarks_turn_id_fkey FOREIGN KEY (turn_id) REFERENCES public.interaction_turns(turn_id) ON DELETE CASCADE;


--
-- TOC entry 3749 (class 2606 OID 17200)
-- Name: bookmarks bookmarks_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.bookmarks
    ADD CONSTRAINT bookmarks_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id);


--
-- TOC entry 3745 (class 2606 OID 17172)
-- Name: citation_references citation_references_citation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.citation_references
    ADD CONSTRAINT citation_references_citation_id_fkey FOREIGN KEY (citation_id) REFERENCES public.citations(citation_id) ON DELETE CASCADE;


--
-- TOC entry 3746 (class 2606 OID 17177)
-- Name: citation_references citation_references_document_chunk_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.citation_references
    ADD CONSTRAINT citation_references_document_chunk_id_fkey FOREIGN KEY (document_chunk_id) REFERENCES public.document_chunks(chunk_id);


--
-- TOC entry 3747 (class 2606 OID 17182)
-- Name: citation_references citation_references_external_query_record_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.citation_references
    ADD CONSTRAINT citation_references_external_query_record_id_fkey FOREIGN KEY (external_query_record_id) REFERENCES public.external_query_records(record_id);


--
-- TOC entry 3739 (class 2606 OID 17092)
-- Name: citations citations_evidence_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.citations
    ADD CONSTRAINT citations_evidence_id_fkey FOREIGN KEY (evidence_id) REFERENCES public.evidences(evidence_id) ON DELETE CASCADE;


--
-- TOC entry 3734 (class 2606 OID 17035)
-- Name: conversation_threads conversation_threads_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.conversation_threads
    ADD CONSTRAINT conversation_threads_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE;


--
-- TOC entry 3723 (class 2606 OID 16876)
-- Name: credit_applications credit_applications_company_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.credit_applications
    ADD CONSTRAINT credit_applications_company_id_fkey FOREIGN KEY (company_id) REFERENCES public.companies(company_id);


--
-- TOC entry 3744 (class 2606 OID 17156)
-- Name: document_chunks document_chunks_content_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT document_chunks_content_id_fkey FOREIGN KEY (content_id) REFERENCES public.document_contents(content_id) ON DELETE CASCADE;


--
-- TOC entry 3738 (class 2606 OID 17078)
-- Name: evidences evidences_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.evidences
    ADD CONSTRAINT evidences_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.investigation_runs(run_id) ON DELETE CASCADE;


--
-- TOC entry 3740 (class 2606 OID 17125)
-- Name: external_query_records external_query_records_external_source_system_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.external_query_records
    ADD CONSTRAINT external_query_records_external_source_system_id_fkey FOREIGN KEY (external_source_system_id) REFERENCES public.external_source_systems(external_source_system_id);


--
-- TOC entry 3741 (class 2606 OID 17135)
-- Name: external_query_records external_query_records_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.external_query_records
    ADD CONSTRAINT external_query_records_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.investigation_runs(run_id) ON DELETE CASCADE;


--
-- TOC entry 3742 (class 2606 OID 17130)
-- Name: external_query_records external_query_records_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.external_query_records
    ADD CONSTRAINT external_query_records_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id);


--
-- TOC entry 3743 (class 2606 OID 17120)
-- Name: external_query_records external_query_records_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.external_query_records
    ADD CONSTRAINT external_query_records_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE;


--
-- TOC entry 3750 (class 2606 OID 17228)
-- Name: feedbacks feedbacks_turn_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.feedbacks
    ADD CONSTRAINT feedbacks_turn_id_fkey FOREIGN KEY (turn_id) REFERENCES public.interaction_turns(turn_id) ON DELETE CASCADE;


--
-- TOC entry 3751 (class 2606 OID 17223)
-- Name: feedbacks feedbacks_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.feedbacks
    ADD CONSTRAINT feedbacks_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id);


--
-- TOC entry 3735 (class 2606 OID 17063)
-- Name: interaction_turns interaction_turns_investigation_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.interaction_turns
    ADD CONSTRAINT interaction_turns_investigation_run_id_fkey FOREIGN KEY (investigation_run_id) REFERENCES public.investigation_runs(run_id);


--
-- TOC entry 3736 (class 2606 OID 17053)
-- Name: interaction_turns interaction_turns_thread_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.interaction_turns
    ADD CONSTRAINT interaction_turns_thread_id_fkey FOREIGN KEY (thread_id) REFERENCES public.conversation_threads(thread_id) ON DELETE CASCADE;


--
-- TOC entry 3737 (class 2606 OID 17058)
-- Name: interaction_turns interaction_turns_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.interaction_turns
    ADD CONSTRAINT interaction_turns_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id);


--
-- TOC entry 3732 (class 2606 OID 17006)
-- Name: knowledge_document_versions knowledge_document_versions_content_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.knowledge_document_versions
    ADD CONSTRAINT knowledge_document_versions_content_id_fkey FOREIGN KEY (content_id) REFERENCES public.document_contents(content_id);


--
-- TOC entry 3733 (class 2606 OID 17001)
-- Name: knowledge_document_versions knowledge_document_versions_knowledge_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.knowledge_document_versions
    ADD CONSTRAINT knowledge_document_versions_knowledge_document_id_fkey FOREIGN KEY (knowledge_document_id) REFERENCES public.knowledge_documents(doc_id);


--
-- TOC entry 3731 (class 2606 OID 16982)
-- Name: knowledge_documents knowledge_documents_knowledge_category_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.knowledge_documents
    ADD CONSTRAINT knowledge_documents_knowledge_category_id_fkey FOREIGN KEY (knowledge_category_id) REFERENCES public.knowledge_categories(knowledge_category_id);


--
-- TOC entry 3728 (class 2606 OID 16951)
-- Name: source_documents source_documents_application_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.source_documents
    ADD CONSTRAINT source_documents_application_id_fkey FOREIGN KEY (application_id) REFERENCES public.credit_applications(application_id);


--
-- TOC entry 3729 (class 2606 OID 16961)
-- Name: source_documents source_documents_content_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.source_documents
    ADD CONSTRAINT source_documents_content_id_fkey FOREIGN KEY (content_id) REFERENCES public.document_contents(content_id);


--
-- TOC entry 3730 (class 2606 OID 16956)
-- Name: source_documents source_documents_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.source_documents
    ADD CONSTRAINT source_documents_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(workspace_id);


--
-- TOC entry 3725 (class 2606 OID 16911)
-- Name: workspace_assignments workspace_assignments_admin_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.workspace_assignments
    ADD CONSTRAINT workspace_assignments_admin_id_fkey FOREIGN KEY (admin_id) REFERENCES public.users(user_id);


--
-- TOC entry 3726 (class 2606 OID 16916)
-- Name: workspace_assignments workspace_assignments_analyst_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.workspace_assignments
    ADD CONSTRAINT workspace_assignments_analyst_id_fkey FOREIGN KEY (analyst_id) REFERENCES public.users(user_id);


--
-- TOC entry 3727 (class 2606 OID 16906)
-- Name: workspace_assignments workspace_assignments_workspace_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.workspace_assignments
    ADD CONSTRAINT workspace_assignments_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(workspace_id);


--
-- TOC entry 3724 (class 2606 OID 16892)
-- Name: workspaces workspaces_credit_application_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: credit
--

ALTER TABLE ONLY public.workspaces
    ADD CONSTRAINT workspaces_credit_application_id_fkey FOREIGN KEY (credit_application_id) REFERENCES public.credit_applications(application_id);


--
-- Migration 0005: Trang Tổng quan hồ sơ (overview_templates, overview_template_sections, workspace_overview_sections)
--

CREATE TABLE public.overview_templates (
    template_id uuid DEFAULT gen_random_uuid() NOT NULL,
    name character varying(200) NOT NULL,
    description text,
    is_active boolean DEFAULT false NOT NULL,
    created_by uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT overview_templates_pkey PRIMARY KEY (template_id),
    CONSTRAINT overview_templates_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(user_id)
);

-- Chỉ một template active tại một thời điểm
CREATE UNIQUE INDEX uq_overview_templates_active ON public.overview_templates USING btree (is_active) WHERE is_active;

CREATE TABLE public.overview_template_sections (
    section_id uuid DEFAULT gen_random_uuid() NOT NULL,
    template_id uuid NOT NULL,
    "position" integer NOT NULL,
    title character varying(200) NOT NULL,
    prompt text NOT NULL,
    width character varying(10) DEFAULT 'FULL'::character varying NOT NULL,
    style character varying(20) DEFAULT 'DEFAULT'::character varying NOT NULL,
    icon character varying(50),
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT overview_template_sections_pkey PRIMARY KEY (section_id),
    CONSTRAINT overview_template_sections_template_id_fkey FOREIGN KEY (template_id) REFERENCES public.overview_templates(template_id) ON DELETE CASCADE,
    CONSTRAINT ck_ots_position CHECK (("position" >= 0)),
    CONSTRAINT ck_ots_width CHECK (((width)::text = ANY (ARRAY['FULL'::text, 'HALF'::text]))),
    CONSTRAINT ck_ots_style CHECK (((style)::text = ANY (ARRAY['DEFAULT'::text, 'HIGHLIGHT'::text, 'WARNING'::text])))
);

CREATE INDEX idx_ots_template ON public.overview_template_sections USING btree (template_id, "position");

-- Kết quả theo hồ sơ: 1 dòng = 1 InteractionTurn; dòng mới nhất là bản hiện hành, dòng cũ là lịch sử.
-- section_id không cascade (section đã có kết quả chỉ được ẩn).
CREATE TABLE public.workspace_overview_sections (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    workspace_id uuid NOT NULL,
    section_id uuid NOT NULL,
    turn_id uuid NOT NULL,
    source_fingerprint character varying(64),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT workspace_overview_sections_pkey PRIMARY KEY (id),
    CONSTRAINT workspace_overview_sections_turn_id_key UNIQUE (turn_id),
    CONSTRAINT workspace_overview_sections_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
    CONSTRAINT workspace_overview_sections_section_id_fkey FOREIGN KEY (section_id) REFERENCES public.overview_template_sections(section_id),
    CONSTRAINT workspace_overview_sections_turn_id_fkey FOREIGN KEY (turn_id) REFERENCES public.interaction_turns(turn_id) ON DELETE CASCADE
);

CREATE INDEX idx_wos_ws_section ON public.workspace_overview_sections USING btree (workspace_id, section_id, created_at DESC);

CREATE TRIGGER trg_overview_templates_updated_at BEFORE UPDATE ON public.overview_templates FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
CREATE TRIGGER trg_overview_template_sections_updated_at BEFORE UPDATE ON public.overview_template_sections FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();


-- Completed on 2026-11-22 09:11:44

--
-- PostgreSQL database dump complete
--

\unrestrict ovitOTiWNxdkGd5dbukSfXuny12jJUB5oJQVpi33YasdO5SQGeXs7AxplIhyYB4

