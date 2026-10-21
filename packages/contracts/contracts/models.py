"""Shared, versioned request/response contracts for the assistant.

These schemas are intentionally transport-level and contain no ERP-specific
field names. Concrete ERP fields stay inside connectors and raw metadata.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

CONTRACT_VERSION = "v1"


class Principal(BaseModel):
    subject: str
    display_name: str
    tenant: str = "local-dev"
    roles: list[str] = Field(default_factory=list)
    teams: list[str] = Field(default_factory=list)
    auth_mode: Literal["oidc", "development"] = "development"


class Provenance(BaseModel):
    source_system: str
    source_ticket_id: str
    source_type: Literal["mock_erp", "legacy_export", "live_erp"]
    cached_at: datetime
    import_run_id: str | None = None
    sync_run_id: str | None = None
    parser_version: str | None = None
    source_reference: str | None = None


class AuthorizationDecision(BaseModel):
    allowed: bool
    principal: str
    policy_version: str
    reason: str


class ErrorResponse(BaseModel):
    code: str
    message: str
    correlation_id: str
    retry_guidance: str | None = None


class TicketEvent(BaseModel):
    id: str
    event_type: str
    actor: str
    text: str
    occurred_at: datetime
    outcome: Literal["success", "failure", "neutral"] = "neutral"


class TicketSummary(BaseModel):
    id: str
    source_ticket_id: str
    title: str
    status: str
    priority: str
    assignment_subject: str | None = None
    assignment_team: str | None = None
    source_type: Literal["mock_erp", "legacy_export", "live_erp"]
    source_updated_at: datetime
    cached_at: datetime
    freshness_status: Literal["fresh", "stale", "unknown"]
    provenance: Provenance
    authorization_decision: AuthorizationDecision


class TicketDetail(TicketSummary):
    description: str
    raw_fields: dict[str, Any] = Field(default_factory=dict)
    events: list[TicketEvent] = Field(default_factory=list)


class EvidenceCard(BaseModel):
    entity_type: Literal["ticket", "document_chunk"]
    entity_id: str
    title: str
    excerpt: str
    citation_offset: int
    source_updated_at: datetime | None = None
    cached_at: datetime | None = None
    provenance: Provenance | None = None
    success_count: int = 0
    failure_count: int = 0
    relevance: float
    confidence: float
    rationale: str
    features: dict[str, float] = Field(default_factory=dict)


class Suggestion(BaseModel):
    id: str
    label: str
    origin: Literal["historical_evidence", "generated_alternative"]
    rank: int
    confidence: float
    rationale: str
    evidence: list[EvidenceCard] = Field(default_factory=list)
    status: Literal["proposed", "accepted", "skipped", "failed"] = "proposed"


class InvestigationStep(BaseModel):
    id: str
    seq: int
    hypothesis: str
    planned_action: str
    approval_required: bool
    risk_class: Literal["read_only", "modifying"]
    status: Literal["pending", "executed", "skipped", "failed"]
    outcome: str | None = None
    error: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)


class Investigation(BaseModel):
    id: str
    ticket_id: str
    state: str
    symptoms: str
    environment: str
    steps: list[InvestigationStep] = Field(default_factory=list)
    suggestions: list[Suggestion] = Field(default_factory=list)
    started_at: datetime
    updated_at: datetime
    closed_at: datetime | None = None


class ClosureDraft(BaseModel):
    id: str
    investigation_id: str
    issue_identification_method: str
    problem_description: str
    solution_provided: str
    evidence_refs: list[str] = Field(default_factory=list)
    factuality: dict[str, Any] = Field(default_factory=dict)
    review_state: Literal["draft", "approved", "exported"] = "draft"
    submission_result: str | None = None


class AuditEvent(BaseModel):
    id: str
    correlation_id: str
    actor: str
    action: str
    resource: str
    decision: str
    policy_version: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ImportReport(BaseModel):
    run_id: str
    filename: str
    fingerprint: str
    parser_version: str
    rows_seen: int
    rows_imported: int
    rows_updated: int
    rows_skipped: int
    rows_quarantined: int
    errors: list[str] = Field(default_factory=list)


class SyncRun(BaseModel):
    id: str
    connector: str
    scope: str
    mode: Literal["initial", "incremental", "on_demand"]
    status: Literal["queued", "running", "completed", "failed"]
    started_at: datetime
    finished_at: datetime | None = None
    counts: dict[str, int] = Field(default_factory=dict)
    cursor: str | None = None
    error_summary: str | None = None
