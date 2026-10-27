-- PostgreSQL baseline for the proposed production datastore.
-- The prototype runs on SQLite via SQLAlchemy metadata; this file is the target
-- schema and is not applied by the local dev path.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE users (
    id BIGSERIAL PRIMARY KEY,
    subject VARCHAR(120) UNIQUE NOT NULL,
    display_name VARCHAR(160) NOT NULL,
    tenant VARCHAR(120) DEFAULT 'local-dev',
    roles JSONB NOT NULL DEFAULT '[]'::jsonb,
    teams JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(40) DEFAULT 'active'
);

CREATE TABLE tickets (
    id BIGSERIAL PRIMARY KEY,
    source_system VARCHAR(80) NOT NULL DEFAULT 'mock_erp',
    source_ticket_id VARCHAR(120) NOT NULL,
    version INTEGER DEFAULT 1,
    title VARCHAR(300) NOT NULL,
    description TEXT DEFAULT '',
    status VARCHAR(60) DEFAULT 'assigned',
    priority VARCHAR(40) DEFAULT 'normal',
    assignment_subject VARCHAR(120),
    assignment_team VARCHAR(120),
    source_type VARCHAR(40) DEFAULT 'mock_erp',
    source_updated_at TIMESTAMPTZ NOT NULL,
    cached_at TIMESTAMPTZ NOT NULL,
    raw_fields JSONB NOT NULL DEFAULT '{}'::jsonb,
    sensitivity VARCHAR(40) DEFAULT 'sensitive',
    content_hash VARCHAR(64),
    import_run_id VARCHAR(80),
    sync_run_id VARCHAR(80),
    parser_version VARCHAR(40),
    source_reference VARCHAR(200),
    CONSTRAINT uq_ticket_version UNIQUE (source_system, source_ticket_id, version)
);
CREATE INDEX ix_tickets_source_ticket_id ON tickets (source_ticket_id);
CREATE INDEX ix_tickets_content_hash ON tickets (content_hash);

CREATE TABLE ticket_access (
    id BIGSERIAL PRIMARY KEY,
    ticket_id BIGINT NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    principal VARCHAR(120) NOT NULL,
    access_type VARCHAR(40) NOT NULL,
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,
    provenance VARCHAR(160) DEFAULT 'mock_erp'
);
CREATE INDEX ix_ticket_access_ticket_id ON ticket_access (ticket_id);
CREATE INDEX ix_ticket_access_principal ON ticket_access (principal);

CREATE TABLE ticket_events (
    id BIGSERIAL PRIMARY KEY,
    ticket_id BIGINT NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    event_type VARCHAR(60) NOT NULL,
    actor VARCHAR(120) DEFAULT 'unknown',
    text TEXT DEFAULT '',
    occurred_at TIMESTAMPTZ NOT NULL,
    outcome VARCHAR(20) DEFAULT 'neutral',
    payload JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX ix_ticket_events_ticket_id ON ticket_events (ticket_id);

CREATE TABLE documents (
    id BIGSERIAL PRIMARY KEY,
    source VARCHAR(160) NOT NULL,
    title VARCHAR(300) NOT NULL,
    classification VARCHAR(40) DEFAULT 'internal',
    acl JSONB NOT NULL DEFAULT '[]'::jsonb,
    content_hash VARCHAR(64),
    parser_version VARCHAR(40)
);

CREATE TABLE document_chunks (
    id BIGSERIAL PRIMARY KEY,
    document_id BIGINT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER DEFAULT 0,
    text TEXT DEFAULT '',
    citation_offset INTEGER DEFAULT 0
);
CREATE INDEX ix_document_chunks_document_id ON document_chunks (document_id);

CREATE TABLE embeddings (
    id BIGSERIAL PRIMARY KEY,
    entity_type VARCHAR(40) NOT NULL,
    entity_id BIGINT NOT NULL,
    model VARCHAR(80) DEFAULT 'lexical-baseline-v1',
    vector vector(768),
    vector_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    content_hash VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE import_runs (
    id BIGSERIAL PRIMARY KEY,
    filename VARCHAR(300) NOT NULL,
    fingerprint VARCHAR(64) NOT NULL,
    parser_version VARCHAR(40) NOT NULL,
    status VARCHAR(40) DEFAULT 'completed',
    counts JSONB NOT NULL DEFAULT '{}'::jsonb,
    errors JSONB NOT NULL DEFAULT '[]'::jsonb,
    actor VARCHAR(120) DEFAULT 'unknown',
    created_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX ix_import_runs_fingerprint ON import_runs (fingerprint);

CREATE TABLE import_row_errors (
    id BIGSERIAL PRIMARY KEY,
    import_run_id BIGINT NOT NULL REFERENCES import_runs(id) ON DELETE CASCADE,
    row_number INTEGER NOT NULL,
    errors JSONB NOT NULL DEFAULT '[]'::jsonb,
    raw_fields JSONB NOT NULL DEFAULT '{}'::jsonb,
    resolved BOOLEAN DEFAULT FALSE
);

CREATE TABLE sync_runs (
    id BIGSERIAL PRIMARY KEY,
    connector VARCHAR(80) NOT NULL,
    scope VARCHAR(200) DEFAULT 'assigned',
    mode VARCHAR(40) DEFAULT 'initial',
    status VARCHAR(40) DEFAULT 'queued',
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    counts JSONB NOT NULL DEFAULT '{}'::jsonb,
    cursor VARCHAR(120),
    error_summary TEXT,
    actor VARCHAR(120) DEFAULT 'unknown'
);

CREATE TABLE investigations (
    id BIGSERIAL PRIMARY KEY,
    ticket_id BIGINT NOT NULL REFERENCES tickets(id),
    user_id BIGINT NOT NULL REFERENCES users(id),
    state VARCHAR(60) DEFAULT 'Ready',
    symptoms TEXT DEFAULT '',
    environment TEXT DEFAULT '',
    policy_context JSONB NOT NULL DEFAULT '{}'::jsonb,
    model_routing JSONB NOT NULL DEFAULT '{}'::jsonb,
    started_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    closed_at TIMESTAMPTZ
);

CREATE TABLE investigation_steps (
    id BIGSERIAL PRIMARY KEY,
    investigation_id BIGINT NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
    seq INTEGER NOT NULL,
    hypothesis TEXT DEFAULT '',
    planned_action TEXT DEFAULT '',
    approval_required BOOLEAN DEFAULT FALSE,
    risk_class VARCHAR(40) DEFAULT 'read_only',
    status VARCHAR(40) DEFAULT 'pending',
    outcome TEXT,
    error TEXT,
    evidence_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE suggestions (
    id BIGSERIAL PRIMARY KEY,
    investigation_id BIGINT NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
    label VARCHAR(300) NOT NULL,
    origin VARCHAR(40) DEFAULT 'historical_evidence',
    rank INTEGER DEFAULT 0,
    features JSONB NOT NULL DEFAULT '{}'::jsonb,
    confidence DOUBLE PRECISION DEFAULT 0,
    rationale TEXT DEFAULT '',
    status VARCHAR(40) DEFAULT 'proposed',
    evidence_ids JSONB NOT NULL DEFAULT '[]'::jsonb
);

CREATE TABLE suggestion_evidence (
    id BIGSERIAL PRIMARY KEY,
    suggestion_id BIGINT NOT NULL REFERENCES suggestions(id) ON DELETE CASCADE,
    entity_type VARCHAR(40) NOT NULL,
    entity_id BIGINT NOT NULL,
    excerpt TEXT DEFAULT '',
    citation_offset INTEGER DEFAULT 0,
    relevance DOUBLE PRECISION DEFAULT 0,
    authorization_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE action_approvals (
    id BIGSERIAL PRIMARY KEY,
    investigation_id BIGINT NOT NULL REFERENCES investigations(id),
    step_id BIGINT REFERENCES investigation_steps(id),
    action_intent TEXT NOT NULL,
    parameters JSONB NOT NULL DEFAULT '{}'::jsonb,
    risk_class VARCHAR(40) DEFAULT 'modifying',
    approver VARCHAR(120),
    decision VARCHAR(40) DEFAULT 'pending',
    decided_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    result JSONB NOT NULL DEFAULT '{}'::jsonb,
    requested_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE closure_drafts (
    id BIGSERIAL PRIMARY KEY,
    investigation_id BIGINT NOT NULL REFERENCES investigations(id),
    issue_identification_method TEXT DEFAULT '',
    problem_description TEXT DEFAULT '',
    solution_provided TEXT DEFAULT '',
    evidence_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
    factuality JSONB NOT NULL DEFAULT '{}'::jsonb,
    review_state VARCHAR(40) DEFAULT 'draft',
    approved_by VARCHAR(120),
    approved_at TIMESTAMPTZ,
    submission_result TEXT,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE audit_events (
    id BIGSERIAL PRIMARY KEY,
    correlation_id VARCHAR(80) NOT NULL,
    actor VARCHAR(120) NOT NULL,
    action VARCHAR(120) NOT NULL,
    resource VARCHAR(200) NOT NULL,
    decision VARCHAR(80) NOT NULL,
    policy_version VARCHAR(40) NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX ix_audit_events_correlation_id ON audit_events (correlation_id);

-- Row-level authorization strategy is enforced in the service layer and
-- reinforced here by policy-managed RLS roles during Phase 5 discovery.
