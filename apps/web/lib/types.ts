export type FreshnessStatus = "fresh" | "stale" | "unknown";
export type SourceType = "mock_erp" | "legacy_export" | "live_erp";

export interface Provenance {
  source_system: string;
  source_ticket_id: string;
  source_type: SourceType;
  cached_at: string;
  import_run_id: string | null;
  sync_run_id: string | null;
  parser_version: string | null;
  source_reference: string | null;
}

export interface AuthorizationDecision {
  allowed: boolean;
  principal: string;
  policy_version: string;
  reason: string;
}

export interface TicketSummary {
  id: string;
  source_ticket_id: string;
  title: string;
  status: string;
  priority: string;
  assignment_subject: string | null;
  assignment_team: string | null;
  source_type: SourceType;
  source_updated_at: string;
  cached_at: string;
  freshness_status: FreshnessStatus;
  provenance: Provenance;
  authorization_decision: AuthorizationDecision;
}

export interface TicketEvent {
  id: string;
  event_type: string;
  actor: string;
  text: string;
  occurred_at: string;
  outcome: "success" | "failure" | "neutral";
}

export interface TicketDetail extends TicketSummary {
  description: string;
  raw_fields: Record<string, unknown>;
  events: TicketEvent[];
}

export interface Principal {
  subject: string;
  display_name: string;
  tenant: string;
  roles: string[];
  teams: string[];
  auth_mode: "oidc" | "development";
}

export interface SyncRun {
  id: string;
  connector: string;
  scope: string;
  mode: "initial" | "incremental" | "on_demand";
  status: "queued" | "running" | "completed" | "failed";
  started_at: string;
  finished_at: string | null;
  counts: Record<string, number>;
  cursor: string | null;
  error_summary: string | null;
}

export interface ImportReport {
  run_id: string;
  filename: string;
  fingerprint: string;
  parser_version: string;
  rows_seen: number;
  rows_imported: number;
  rows_updated: number;
  rows_skipped: number;
  rows_quarantined: number;
  errors: string[];
}

export interface ApiError {
  code: string;
  message: string;
  correlation_id: string;
  retry_guidance?: string | null;
}

export interface EvidenceCard {
  entity_type: "ticket" | "document_chunk";
  entity_id: string;
  title: string;
  excerpt: string;
  citation_offset: number;
  source_updated_at: string | null;
  cached_at: string | null;
  provenance: Provenance | null;
  success_count: number;
  failure_count: number;
  relevance: number;
  confidence: number;
  rationale: string;
  features: Record<string, number>;
}

export interface Suggestion {
  id: string;
  label: string;
  origin: "historical_evidence" | "generated_alternative";
  rank: number;
  confidence: number;
  rationale: string;
  evidence: EvidenceCard[];
  status: "proposed" | "accepted" | "skipped" | "failed";
}

export interface InvestigationStep {
  id: string;
  seq: number;
  hypothesis: string;
  planned_action: string;
  approval_required: boolean;
  risk_class: "read_only" | "modifying";
  status: "pending" | "executed" | "skipped" | "failed";
  outcome: string | null;
  error: string | null;
  evidence_ids: string[];
}

export interface Investigation {
  id: string;
  ticket_id: string;
  state: string;
  symptoms: string;
  environment: string;
  steps: InvestigationStep[];
  suggestions: Suggestion[];
  started_at: string;
  updated_at: string;
  closed_at: string | null;
}

export interface ClosureDraft {
  id: string;
  investigation_id: string;
  issue_identification_method: string;
  problem_description: string;
  solution_provided: string;
  evidence_refs: string[];
  factuality: {
    sections_present?: boolean;
    evidence_count?: number;
    unsupported_claims?: string[];
    checked_at?: string;
  };
  review_state: "draft" | "approved" | "exported";
  submission_result: string | null;
}
