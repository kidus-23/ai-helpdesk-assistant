"""SQLAlchemy schema for the local assistant store.

The schema mirrors the logical entities in PROJECT_PLAN.md §5. SQLite is the
runnable prototype target; db/migrations/001_baseline.sql holds the equivalent
PostgreSQL baseline for the proposed production datastore.
"""

from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    subject = Column(String(120), unique=True, nullable=False, index=True)
    display_name = Column(String(160), nullable=False)
    tenant = Column(String(120), default="local-dev")
    roles = Column(JSON, default=list)
    teams = Column(JSON, default=list)
    status = Column(String(40), default="active")


class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = (
        UniqueConstraint("source_system", "source_ticket_id", "version"),
    )

    id = Column(Integer, primary_key=True)
    source_system = Column(String(80), nullable=False, default="mock_erp")
    source_ticket_id = Column(String(120), nullable=False, index=True)
    version = Column(Integer, default=1)
    title = Column(String(300), nullable=False)
    description = Column(Text, default="")
    status = Column(String(60), default="assigned")
    priority = Column(String(40), default="normal")
    assignment_subject = Column(String(120), nullable=True)
    assignment_team = Column(String(120), nullable=True)
    source_type = Column(String(40), default="mock_erp", index=True)
    source_updated_at = Column(DateTime, nullable=False)
    cached_at = Column(DateTime, nullable=False)
    raw_fields = Column(JSON, default=dict)
    sensitivity = Column(String(40), default="sensitive")
    content_hash = Column(String(64), index=True)
    import_run_id = Column(String(80), nullable=True)
    sync_run_id = Column(String(80), nullable=True)
    parser_version = Column(String(40), nullable=True)
    source_reference = Column(String(200), nullable=True)

    access_entries = relationship(
        "TicketAccess", back_populates="ticket", cascade="all, delete-orphan"
    )
    events = relationship(
        "TicketEvent", back_populates="ticket", cascade="all, delete-orphan"
    )


class TicketAccess(Base):
    __tablename__ = "ticket_access"

    id = Column(Integer, primary_key=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False, index=True)
    principal = Column(String(120), nullable=False, index=True)
    access_type = Column(String(40), nullable=False)
    valid_from = Column(DateTime, nullable=True)
    valid_to = Column(DateTime, nullable=True)
    provenance = Column(String(160), default="mock_erp")

    ticket = relationship("Ticket", back_populates="access_entries")


class TicketEvent(Base):
    __tablename__ = "ticket_events"

    id = Column(Integer, primary_key=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False, index=True)
    event_type = Column(String(60), nullable=False)
    actor = Column(String(120), default="unknown")
    text = Column(Text, default="")
    occurred_at = Column(DateTime, nullable=False)
    outcome = Column(String(20), default="neutral")
    payload = Column(JSON, default=dict)

    ticket = relationship("Ticket", back_populates="events")


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True)
    source = Column(String(160), nullable=False)
    title = Column(String(300), nullable=False)
    classification = Column(String(40), default="internal")
    acl = Column(JSON, default=list)
    content_hash = Column(String(64), nullable=True)
    parser_version = Column(String(40), nullable=True)

    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(Integer, primary_key=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    chunk_index = Column(Integer, default=0)
    text = Column(Text, default="")
    citation_offset = Column(Integer, default=0)

    document = relationship("Document", back_populates="chunks")


class Embedding(Base):
    __tablename__ = "embeddings"

    id = Column(Integer, primary_key=True)
    entity_type = Column(String(40), nullable=False)
    entity_id = Column(Integer, nullable=False)
    model = Column(String(80), default="lexical-baseline-v1")
    vector_json = Column(JSON, default=dict)
    content_hash = Column(String(64), nullable=True)
    created_at = Column(DateTime, nullable=False)


class ImportRun(Base):
    __tablename__ = "import_runs"

    id = Column(Integer, primary_key=True)
    filename = Column(String(300), nullable=False)
    fingerprint = Column(String(64), nullable=False, index=True)
    parser_version = Column(String(40), nullable=False)
    status = Column(String(40), default="completed")
    counts = Column(JSON, default=dict)
    errors = Column(JSON, default=list)
    actor = Column(String(120), default="unknown")
    created_at = Column(DateTime, nullable=False)


class ImportRowError(Base):
    __tablename__ = "import_row_errors"

    id = Column(Integer, primary_key=True)
    import_run_id = Column(Integer, ForeignKey("import_runs.id"), nullable=False, index=True)
    row_number = Column(Integer, nullable=False)
    errors = Column(JSON, default=list)
    raw_fields = Column(JSON, default=dict)
    resolved = Column(Boolean, default=False)


class SyncRun(Base):
    __tablename__ = "sync_runs"

    id = Column(Integer, primary_key=True)
    connector = Column(String(80), nullable=False)
    scope = Column(String(200), default="assigned")
    mode = Column(String(40), default="initial")
    status = Column(String(40), default="queued")
    started_at = Column(DateTime, nullable=False)
    finished_at = Column(DateTime, nullable=True)
    counts = Column(JSON, default=dict)
    cursor = Column(String(120), nullable=True)
    error_summary = Column(Text, nullable=True)
    actor = Column(String(120), default="unknown")


class Investigation(Base):
    __tablename__ = "investigations"

    id = Column(Integer, primary_key=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    state = Column(String(60), default="Ready")
    symptoms = Column(Text, default="")
    environment = Column(Text, default="")
    policy_context = Column(JSON, default=dict)
    model_routing = Column(JSON, default=dict)
    started_at = Column(DateTime, nullable=False)
    updated_at = Column(DateTime, nullable=False)
    closed_at = Column(DateTime, nullable=True)

    steps = relationship(
        "InvestigationStep", back_populates="investigation", cascade="all, delete-orphan"
    )
    suggestions = relationship(
        "Suggestion", back_populates="investigation", cascade="all, delete-orphan"
    )


class InvestigationStep(Base):
    __tablename__ = "investigation_steps"

    id = Column(Integer, primary_key=True)
    investigation_id = Column(
        Integer, ForeignKey("investigations.id"), nullable=False, index=True
    )
    seq = Column(Integer, nullable=False)
    hypothesis = Column(Text, default="")
    planned_action = Column(Text, default="")
    approval_required = Column(Boolean, default=False)
    risk_class = Column(String(40), default="read_only")
    status = Column(String(40), default="pending")
    outcome = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
    evidence_ids = Column(JSON, default=list)
    created_at = Column(DateTime, nullable=False)

    investigation = relationship("Investigation", back_populates="steps")


class Suggestion(Base):
    __tablename__ = "suggestions"

    id = Column(Integer, primary_key=True)
    investigation_id = Column(
        Integer, ForeignKey("investigations.id"), nullable=False, index=True
    )
    label = Column(String(300), nullable=False)
    origin = Column(String(40), default="historical_evidence")
    rank = Column(Integer, default=0)
    features = Column(JSON, default=dict)
    confidence = Column(Float, default=0.0)
    rationale = Column(Text, default="")
    status = Column(String(40), default="proposed")
    evidence_ids = Column(JSON, default=list)

    investigation = relationship("Investigation", back_populates="suggestions")


class SuggestionEvidence(Base):
    __tablename__ = "suggestion_evidence"

    id = Column(Integer, primary_key=True)
    suggestion_id = Column(Integer, ForeignKey("suggestions.id"), nullable=False, index=True)
    entity_type = Column(String(40), nullable=False)
    entity_id = Column(Integer, nullable=False)
    excerpt = Column(Text, default="")
    citation_offset = Column(Integer, default=0)
    relevance = Column(Float, default=0.0)
    authorization_snapshot = Column(JSON, default=dict)
    created_at = Column(DateTime, nullable=False)


class ActionApproval(Base):
    __tablename__ = "action_approvals"

    id = Column(Integer, primary_key=True)
    investigation_id = Column(
        Integer, ForeignKey("investigations.id"), nullable=False, index=True
    )
    step_id = Column(Integer, ForeignKey("investigation_steps.id"), nullable=True)
    action_intent = Column(Text, nullable=False)
    parameters = Column(JSON, default=dict)
    risk_class = Column(String(40), default="modifying")
    approver = Column(String(120), nullable=True)
    decision = Column(String(40), default="pending")
    decided_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    result = Column(JSON, default=dict)
    requested_at = Column(DateTime, nullable=False)


class ClosureDraft(Base):
    __tablename__ = "closure_drafts"

    id = Column(Integer, primary_key=True)
    investigation_id = Column(
        Integer, ForeignKey("investigations.id"), nullable=False, index=True
    )
    issue_identification_method = Column(Text, default="")
    problem_description = Column(Text, default="")
    solution_provided = Column(Text, default="")
    evidence_refs = Column(JSON, default=list)
    factuality = Column(JSON, default=dict)
    review_state = Column(String(40), default="draft")
    approved_by = Column(String(120), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    submission_result = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True)
    correlation_id = Column(String(80), nullable=False, index=True)
    actor = Column(String(120), nullable=False)
    action = Column(String(120), nullable=False)
    resource = Column(String(200), nullable=False)
    decision = Column(String(80), nullable=False)
    policy_version = Column(String(40), nullable=False)
    event_metadata = Column("metadata", JSON, default=dict)
    created_at = Column(DateTime, nullable=False)
