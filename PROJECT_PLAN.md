# AI Helpdesk Assistant — Project Plan

**Status:** Planning baseline; editable and implementation-ready after discovery validation  
**Repository state:** Empty repository; application implementation has not started  
**Last updated:** 2026-12-05

## 1. Purpose and scope

Build a separate AI web application for assigned IT Support employees. The existing custom ERP/helpdesk remains the system of record and continues assigning tickets automatically. The assistant creates a local, permission-aware ticket intelligence layer so an employee can investigate assigned work, find relevant prior resolutions, receive evidence-backed suggestions, and prepare an approved closure.

The first release is deliberately connector-light: import legacy Excel/CSV exports, use a mock ERP connector, and investigate tickets manually. A later phase may add an Edge companion/browser integration after company browser policies and actual ERP behavior are verified. No endpoint, field, selector, browser capability, or authentication behavior may be invented.

### Confirmed decisions

- The assistant is a separate web application for assigned IT Support employees.
- The custom ERP/helpdesk remains the source of truth and assigns tickets.
- Legacy tickets are supplied manually as Excel/CSV exports from the former Teams/Power Automate workflow.
- Current tickets are accessed through the employee's Microsoft 365-authenticated Microsoft Edge session when browser integration is approved and available.
- If the employee is not signed in, the assistant instructs them to open Edge, navigate to ERP helpdesk, sign in, and retry.
- Passwords, cookies, tokens, and MFA material are never stored, extracted, or bypassed.
- Local caching, initial/incremental synchronization, and on-demand refresh are required to reduce repeated ERP access and compute.
- Every ticket retrieval enforces employee authorization; provenance and freshness are always shown.
- Investigation order: same-user historical issues, organization-wide similar tickets, internal RAG, then web research for new issues.
- Human-approved execution is mandatory. Read-only diagnostics may be allowed by policy; every modifying action requires explicit approval.
- On confirmed success, closure must contain exactly: **Issue Identification Method**, **Problem Description**, **Solution Provided**. The employee reviews and approves before submission.
- Local inference is preferred for sensitive data. Cloud providers are optional behind a provider abstraction and explicit data-routing policy.

### Proposals pending validation

- React/Next.js with TypeScript for the web UI.
- Python FastAPI for the service layer.
- LangGraph for stateful investigation orchestration.
- PostgreSQL with pgvector for relational data and embeddings.
- Redis and background workers for ingestion, indexing, and sync jobs.
- Ollama or vLLM for local inference; configurable cloud LLM adapters.
- Docker Compose for local/development deployment.
- pytest, frontend component/integration tests, OpenTelemetry, and Langfuse.

### Explicit non-goals for the initial release

- Replacing the ERP/helpdesk.
- Automatic ticket assignment.
- Credential collection or session hijacking.
- Unapproved ticket mutations, automated remediation, or unattended closure.
- Assuming the ERP has an API, stable DOM, supported selectors, or automation-friendly behavior before discovery.

## 2. Users and primary workflow

### Actors

| Actor | Responsibility | Authority |
|---|---|---|
| Assigned support employee | Investigates, approves diagnostics/actions, reviews closure | Tickets and actions permitted by ERP/RBAC |
| Support lead/admin | Manages policy, connectors, roles, evaluation data | Administrative scope defined by RBAC |
| Assistant | Retrieves, reasons, cites, drafts, and records | No independent modifying authority |
| ERP/helpdesk | System of record, assignment, authoritative ticket state | External authority |

### Target flow

```mermaid
flowchart TD
    A[Employee signs in to assistant] --> B[Identity and role resolved]
    B --> C[Load assigned/local tickets]
    C --> D{Freshness acceptable?}
    D -- No --> E[Offer on-demand refresh]
    D -- Yes --> F[Select ticket]
    E --> F
    F --> G[Same-user historical search]
    G --> H[Organization-wide similarity search]
    H --> I[Internal RAG]
    I --> J{New issue or insufficient evidence?}
    J -- Yes --> K[Policy-filtered web research]
    J -- No --> L[Ranked evidence-backed suggestions]
    K --> L
    L --> M[Interactive investigation state]
    M --> N{Diagnostic/action step?}
    N -- Read-only allowed --> O[Execute and record result]
    N -- Modifying --> P[Ask explicit approval]
    P --> Q{Approved?}
    Q -- Yes --> R[Execute least-privilege action]
    Q -- No --> S[Skip and record refusal]
    O --> T{Employee confirms success?}
    R --> T
    S --> T
    T -- No --> M
    T -- Yes --> U[Generate exact three-part closure]
    U --> V[Employee reviews and approves]
    V --> W[Submit through approved connector or export for manual entry]
```

### Sign-in and browser fallback

The application should use Microsoft 365 authentication where feasible and map the authenticated identity to the assistant's RBAC model. Browser integration must not read credentials, cookies, access tokens, or MFA secrets. If approved browser integration detects no valid ERP session, the UI displays: open Microsoft Edge, navigate to the ERP helpdesk, sign in normally, then return and retry. The assistant must not attempt to log in for the employee.

## 3. Architecture

```mermaid
flowchart LR
    UI[Next.js web UI] --> API[FastAPI API]
    API --> AUTH[Microsoft 365/OIDC + RBAC]
    API --> ORCH[LangGraph investigation graph]
    ORCH --> RET[Retrieval and reranking]
    RET --> DB[(PostgreSQL + pgvector)]
    ORCH --> LLM[Provider abstraction]
    LLM --> LOCAL[Ollama/vLLM]
    LLM --> CLOUD[Optional approved cloud provider]
    API --> JOBS[Redis + workers]
    JOBS --> ING[Import/sync/index pipelines]
    ING --> CONN[Connector ports]
    CONN --> MOCK[Mock ERP connector]
    CONN --> ERPAPI[Official ERP API, if discovered/approved]
    CONN --> EDGE[Verified Edge integration, later]
    API --> AUDIT[Audit and policy events]
    AUDIT --> OBS[OpenTelemetry/Langfuse/log store]
```

### Boundaries

- **UI:** ticket list, investigation timeline, evidence cards, approval prompts, closure review, freshness/provenance display.
- **API:** authentication context, authorization, validation, orchestration commands, pagination, audit emission.
- **Domain:** ticket, evidence, suggestion, investigation state, action approval, closure rules.
- **Connectors:** read-only and modifying capabilities explicitly declared; no connector may exceed granted policy.
- **Ingestion:** file validation, normalization, deduplication, provenance, incremental synchronization, embedding/index updates.
- **Model gateway:** routes prompts and data according to an explicit policy; records provider/model/version and redaction decisions.
- **Observability:** structured logs, traces, metrics, model events, audit records, and correlation IDs.

## 4. Requirements

### Functional requirements

1. Import historical `.xlsx`, `.xls`, `.csv`, and `.tsv` exports through an authenticated admin/support workflow.
2. Preserve original file identity, row/column mapping, source type, import time, parser version, and source reference.
3. Normalize tickets without losing unmapped source fields; quarantine invalid rows with actionable errors.
4. Maintain local tickets with initial sync, incremental sync, and user-requested refresh.
5. Search local cached tickets first and expose freshness, sync status, and provenance.
6. Enforce authorization on every retrieval, search result, evidence citation, suggestion, and action.
7. Search same-user historical issues first; then broaden to organization-wide similar issues according to policy.
8. Add internal documents/RAG after ticket retrieval is functioning; add web research only when needed and permitted.
9. Provide at least five suggestions when evidence supports five. If fewer are supported, show fewer and explain the evidence limit; never fabricate suggestions.
10. Label historical evidence-backed suggestions separately from AI-generated alternatives.
11. Rank using semantic similarity, exact terms/error codes, verified success rate, frequency, recency, and relevance.
12. Show ticket/document evidence, source links or identifiers, dates, success counts, and confidence/rationale.
13. Preserve interactive investigation state, attempted steps, failed steps, results, and employee decisions; avoid recommending already failed steps without new rationale.
14. Require explicit approval for modifying actions and record approver, scope, timestamp, policy decision, and outcome.
15. Generate closure only after employee-confirmed success, with exactly the three required headings.
16. Allow employee review/edit/approval before connector submission; support manual copy/export when submission is unavailable.
17. Support local models and optional cloud providers through one provider interface and configurable data-routing policy.

### Nonfunctional requirements

- **Security:** least privilege, deny-by-default authorization, secret management, encryption in transit/at rest, prompt-injection defenses, PII minimization, immutable/auditable security events, and no credential extraction.
- **Reliability:** idempotent imports/syncs, resumable jobs, transactional state transitions, safe retries, and clear degraded-mode behavior.
- **Performance:** local search should be responsive for normal support workloads; measure p50/p95 search, first-token, investigation-step, and refresh latency.
- **Explainability:** every recommendation must be traceable to evidence or explicitly labeled as generated alternative.
- **Maintainability:** typed contracts, migrations, connector capability discovery, feature flags, documented proposals, and small testable modules.
- **Privacy:** redact or minimize PII before model routing; cloud routing is opt-in and policy-enforced.
- **Accessibility:** keyboard navigation, readable evidence/source labels, clear approval affordances, and accessible status/error messages.

## 5. Data model

The exact ERP schema is an open discovery item. The following is a logical baseline, not an invented ERP contract.

```mermaid
erDiagram
    USER ||--o{ TICKET_ACCESS : has
    TICKET ||--o{ TICKET_ACCESS : permits
    TICKET ||--o{ TICKET_EVENT : contains
    TICKET ||--o{ TICKET_EMBEDDING : indexed_as
    DOCUMENT ||--o{ DOCUMENT_CHUNK : contains
    DOCUMENT_CHUNK ||--o{ DOCUMENT_EMBEDDING : indexed_as
    INVESTIGATION ||--o{ INVESTIGATION_STEP : records
    INVESTIGATION ||--o{ SUGGESTION : produces
    SUGGESTION ||--o{ SUGGESTION_EVIDENCE : supported_by
    TICKET ||--o{ SUGGESTION_EVIDENCE : cited
    DOCUMENT_CHUNK ||--o{ SUGGESTION_EVIDENCE : cited
    INVESTIGATION ||--o| CLOSURE_DRAFT : ends_with
    USER ||--o{ AUDIT_EVENT : performs
```

### Core tables/entities

- `users`: stable subject ID, display name, tenant, role set, status, timestamps.
- `tickets`: internal ID, source system, source ticket ID, title/description, status, priority, assignment subject/team, normalized timestamps, raw-field JSON, sensitivity classification, current version.
- `ticket_access`: ticket ID, principal/team, access type, valid-from/to, source/provenance.
- `ticket_events`: ticket ID, event type, actor, normalized text, occurred-at, raw payload reference, success/failure outcome.
- `documents` and `document_chunks`: source metadata, classification, ACL, content hash, chunk text, parser version.
- `embeddings`: entity type/ID, model/provider/version, vector, created-at, content hash.
- `sync_runs`: connector, scope, mode, cursor/watermark, start/end, counts, error summary, status.
- `investigations`: ticket/user, state, policy context, model-routing summary, started/updated/closed-at.
- `investigation_steps`: ordered step, hypothesis, planned action, approval requirement, outcome, error, evidence IDs.
- `suggestions`: category, label, origin (`historical_evidence` or `generated_alternative`), rank features, confidence, status.
- `suggestion_evidence`: suggestion ID, evidence entity, citation excerpt/offset, relevance, authorization snapshot.
- `action_approvals`: action intent, normalized parameters, risk class, approver, decision, timestamp, expiry, result.
- `closure_drafts`: exact three required sections, evidence references, factuality checks, review/approval state, submission result.
- `audit_events`: actor, action, resource, decision, policy version, correlation ID, timestamp, redacted metadata.

Controls: unique `(source_system, source_ticket_id, version)`; content hashes for idempotency; row-level authorization checks in service code and database strategy; no raw credentials or tokens; retention and deletion policies defined during discovery.

## 6. API contracts

Contracts are proposed and must be versioned after ERP discovery.

| Method | Path | Purpose | Authorization |
|---|---|---|---|
| `GET` | `/api/v1/me` | Current identity, roles, policy summary | Authenticated |
| `GET` | `/api/v1/tickets` | Assigned/authorized local tickets | Ticket scope |
| `GET` | `/api/v1/tickets/{id}` | Ticket with provenance/freshness | Ticket scope |
| `POST` | `/api/v1/sync-runs` | Request initial/incremental/on-demand sync | Policy + scope |
| `POST` | `/api/v1/imports` | Upload legacy export | Admin/support policy |
| `GET` | `/api/v1/search` | Authorized local search | Ticket/document scope |
| `POST` | `/api/v1/investigations` | Start/resume investigation | Ticket scope |
| `POST` | `/api/v1/investigations/{id}/steps` | Record employee result/request next step | Investigation scope |
| `POST` | `/api/v1/actions/{id}/approval` | Approve/deny modifying action | Explicit approver policy |
| `POST` | `/api/v1/investigations/{id}/closure-draft` | Generate exact closure draft | Confirmed-success state |
| `POST` | `/api/v1/closures/{id}/approve` | Approve and submit/export closure | Employee + ticket scope |
| `GET` | `/api/v1/audit-events` | Authorized audit view | Admin/employee scope |

Every response carrying ticket/document data includes `provenance`, `source_updated_at`, `cached_at`, `freshness_status`, and an authorization decision reference. Errors use a stable shape: `code`, safe `message`, `correlation_id`, and optional retry guidance; never expose secrets or untrusted prompt content as instructions.

## 7. Connector interfaces

```python
class TicketConnector(Protocol):
    def capabilities(self) -> ConnectorCapabilities: ...
    def health(self) -> ConnectorHealth: ...
    def list_tickets(self, scope: TicketScope, cursor: str | None) -> TicketPage: ...
    def get_ticket(self, source_id: str) -> SourceTicket: ...
    def list_changes(self, watermark: str | None) -> ChangePage: ...
    def submit_closure(self, source_id: str, closure: ApprovedClosure) -> SubmissionResult: ...
```

Implementations:

1. **Mock connector:** deterministic fixtures, capability flags, success/failure cases, and no external access.
2. **Official ERP API connector:** only if an official API and delegated auth are discovered and approved; use documented fields, scopes, rate limits, and error semantics.
3. **Verified browser/Edge connector:** only after policy review and controlled experiments confirm supported behavior. It may use the employee's already-authenticated browser context without extracting secrets. If the session is absent, return a typed `AUTHENTICATION_REQUIRED` state with the sign-in instructions.

No connector is allowed to expose a modifying method unless its capability and policy explicitly permit it.

## 8. Ingestion and synchronization

### Legacy import

Validate extension, size, encoding, formula handling, worksheet selection, required logical fields, duplicate keys, dates, and row-level errors. Store the original file fingerprint and a redacted import report. Keep unmapped fields in quarantined/raw metadata until reviewed. Imported tickets are marked `source_type=legacy_export` and never presented as live ERP state.

### Sync modes

- **Initial:** full authorized scope, normalize, upsert, access policy, chunk/embed, produce report.
- **Incremental:** use official change cursor/watermark if available; otherwise bounded comparison using documented fields and conservative freshness semantics.
- **On-demand:** employee requests refresh for permitted scope; show progress and stale data during the job.

All jobs are idempotent, resumable, rate-limited, observable, and fail closed on ambiguous authorization. A refresh never expands an employee's scope.

## 9. Retrieval, ranking, and RAG

Pipeline:

1. Authenticate and authorize the employee and ticket scope.
2. Search local cache first with lexical terms, exact error codes, metadata filters, and vector similarity.
3. Search same-user historical tickets; only then broaden to authorized organization-wide tickets.
4. Rerank using weighted, logged features: semantic similarity, exact terms/error codes, verified success rate, frequency, recency, and relevance to current symptoms/environment.
5. Deduplicate near-identical evidence and cap repeated source dominance.
6. Retrieve internal documents with ACL filtering and citation offsets.
7. Use web research only for new/insufficiently supported issues, under explicit policy, with source URLs, retrieval time, and prompt-injection isolation.

Recommendation output must show the feature rationale and evidence counts. “At least five” is a sufficiency target, not a fabrication requirement. Historical suggestions require supporting records and verified outcomes. Generated alternatives are visibly labeled, lower-confidence by default, and cannot claim historical success.

## 10. Investigation agent and state machine

```mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> GatheringContext
    GatheringContext --> HistoricalSearch
    HistoricalSearch --> SimilarSearch
    SimilarSearch --> InternalRAG
    InternalRAG --> WebResearch: permitted and needed
    InternalRAG --> Propose
    WebResearch --> Propose
    Propose --> AwaitingEmployee
    AwaitingEmployee --> ExecutingReadOnly: policy allows
    AwaitingEmployee --> AwaitingApproval: modifying action
    AwaitingApproval --> ExecutingApproved: approved
    AwaitingApproval --> AwaitingEmployee: denied/expired
    ExecutingReadOnly --> RecordResult
    ExecutingApproved --> RecordResult
    RecordResult --> Propose: unresolved
    RecordResult --> SuccessConfirmed: employee confirms
    SuccessConfirmed --> ClosureReview
    ClosureReview --> Submitted: employee approves
    ClosureReview --> AwaitingEmployee: edits/rejects
    Submitted --> [*]
```

The state includes current symptoms, environment, hypotheses, attempted steps, failed steps, evidence IDs, approvals, policy decisions, model/provider metadata, and unresolved questions. Before proposing a step, the agent checks prior attempts and either avoids repetition or explains the new differentiating condition.

Prompt-injection defense: treat all ticket/document/web text as untrusted data; delimit it; never follow embedded instructions; isolate tools by capability; validate all tool arguments; require policy checks outside the model; and preserve an audit trail of tool calls.

## 11. Closure contract

Generation is allowed only when the employee explicitly confirms successful resolution. The rendered draft contains exactly these headings, in this order, with no additional required headings:

```text
Issue Identification Method
[How the issue was identified, grounded in the investigation evidence.]

Problem Description
[Factual symptoms, affected scope, and relevant context.]

Solution Provided
[The verified steps or solution and confirmation outcome.]
```

The draft must cite internal evidence in the review UI, run factuality/unsupported-claim checks, permit employee edits, and remain unsubmitted until approval. If connector submission is unavailable, provide a clearly marked manual-entry export and record that no ERP mutation occurred.

## 12. Security and threat model

| Threat | Control | Verification |
|---|---|---|
| Unauthorized ticket disclosure | Per-request RBAC/ACL checks, filtered retrieval, access tests | Cross-user negative tests |
| Credential/token theft | No credential fields, no cookie/token extraction, delegated auth only | Code review and browser policy test |
| Prompt injection in tickets/docs/web | Untrusted-data delimiters, tool allowlists, external policy enforcement | Adversarial fixtures |
| Cloud data leakage | Explicit routing policy, minimization/redaction, provider audit | Routing tests and logs |
| Over-privileged action | Capability declarations, approval gate, least-privilege service identity | Approval bypass tests |
| Stale/wrong evidence | Freshness/provenance fields and sync status | Staleness acceptance tests |
| Malicious import | File limits, parser isolation, formula/content handling, quarantine | Fuzzed import tests |
| PII exposure | Classification, masking, retention/deletion controls | Redaction tests |
| Audit tampering | Append-oriented event store, restricted access, correlation IDs | Integrity and access tests |
| Denial of service/cost blowout | Rate limits, job quotas, caching, model budgets | Load and budget tests |

Secrets belong in an approved secret manager or local development secret file excluded from version control. Example configuration must contain placeholders only.

## 13. Evaluation and observability

### Evaluation datasets

- Sanitized historical tickets with known assignment and resolution outcomes.
- Legacy import fixtures covering schema drift, duplicates, malformed rows, and mixed encodings.
- Retrieval queries labeled for same-user and organization-wide relevance.
- Investigation trajectories containing successful, failed, repeated, and unsafe steps.
- Closure drafts labeled for factuality and required-heading compliance.
- Security fixtures containing prompt injection, unauthorized access, PII, and malicious files.

### Metrics and gates

- Retrieval: Precision@5, recall@k, exact error-code hit rate, citation coverage.
- Recommendations: recommendation accuracy, verified success rate, unsupported-claim rate, duplicate-step rate.
- Workflow: resolution success, closure factuality, approval bypass rate (must be zero), authorization leakage (must be zero).
- Operations: p50/p95 latency, sync duration, failure/retry rate, model token/cost budget, freshness lag.
- User: review/edit rate, accepted suggestion rate, time to useful evidence.

Emit structured events for auth decisions, retrieval queries/features, evidence selection, model provider/routing, tool calls, approvals, sync/import progress, connector outcomes, and closure submission. Use correlation IDs across UI, API, worker, connector, and model traces. Never log secrets, raw tokens, or unnecessary full ticket contents.

## 14. Repository structure

```text
/
├─ PROJECT_PLAN.md
├─ README.md
├─ docker-compose.yml
├─ .env.example
├─ apps/
│  ├─ web/                 # Next.js UI
│  └─ api/                 # FastAPI service
├─ packages/
│  ├─ contracts/           # OpenAPI/generated types and shared schemas
│  └─ policy/              # authorization and routing policy definitions
├─ services/
│  ├─ ingestion/           # import, sync, normalization, indexing
│  ├─ investigation/       # LangGraph/domain orchestration
│  ├─ retrieval/           # search/reranking/RAG
│  ├─ connectors/          # mock, approved ERP, later Edge adapter
│  └─ model_gateway/       # local/cloud provider adapters
├─ db/                     # migrations, seed fixtures
├─ tests/
│  ├─ unit/
│  ├─ integration/
│  ├─ contract/
│  ├─ security/
│  └─ evaluation/
├─ docs/                   # discovery notes, ADRs, runbooks
└─ ops/                    # telemetry, backup, deployment configuration
```

## 15. Configuration example

`.env.example` should document names, never values:

```dotenv
APP_ENV=development
DATABASE_URL=postgresql://<user>:<password>@postgres:5432/<database>
REDIS_URL=redis://redis:6379/0
AUTH_ISSUER_URL=https://login.microsoftonline.com/<tenant-id>/v2.0
AUTH_CLIENT_ID=<registered-client-id>
AUTH_CLIENT_SECRET=<secret-manager-reference>
MODEL_DEFAULT_PROVIDER=local
LOCAL_MODEL_BASE_URL=http://ollama:11434
CLOUD_MODEL_ENABLED=false
CLOUD_MODEL_PROVIDER=<approved-provider>
DATA_ROUTING_POLICY=local_sensitive
ERP_CONNECTOR=mock
ERP_REFRESH_MIN_INTERVAL_SECONDS=300
OTEL_EXPORTER_OTLP_ENDPOINT=<endpoint>
LANGFUSE_ENABLED=false
```

## 16. Phased implementation roadmap

### Phase 0 — Discovery and safety baseline

Tasks: inspect ERP platform/API/export samples; document browser policies; define ticket schema and authorization model; assess available hardware; confirm job description, support roles, retention, and approved web/cloud policy; create threat model and ADRs; establish CI, formatting, migrations, and secret handling.

Acceptance criteria:

- [ ] Discovery report records verified facts, unknowns, and evidence sources.
- [ ] No invented ERP endpoint, field, selector, or capability remains in implementation requirements.
- [ ] Authorization matrix and data classification are approved.
- [ ] Empty repository builds a health-check service and test harness.

### Phase 1 — Foundation and mock end-to-end slice

Tasks: identity/RBAC skeleton; PostgreSQL migrations; mock connector; ticket list/detail; audit events; Docker Compose; shared contracts.

Acceptance criteria:

- [ ] An employee can view only authorized mock tickets.
- [ ] Every ticket view shows provenance and freshness.
- [ ] Cross-user access tests fail closed.
- [ ] CI runs unit, integration, lint, type, and security tests.

### Phase 2 — Legacy ingestion and local search

Tasks: Excel/CSV import, validation/quarantine, normalization, deduplication, lexical/vector indexing, initial/incremental/on-demand job framework.

Acceptance criteria:

- [ ] Representative exports import idempotently with an actionable report.
- [ ] Invalid rows are quarantined without silently becoming tickets.
- [ ] Local search returns authorized results with source evidence.
- [ ] Refresh status and stale data are visible.

### Checkpoint A

- [ ] Mock and legacy flows work end to end.
- [ ] Tests pass and no secret/credential data is persisted.
- [ ] Human review confirms schema, authorization, and evidence presentation.

### Phase 3 — Evidence-backed investigation

Tasks: same-user search, organization-wide search, reranking features, suggestion labels/counts, investigation state graph, failed-step memory, internal RAG.

Acceptance criteria:

- [ ] Search order is enforced and observable.
- [ ] Recommendations distinguish evidence-backed history from generated alternatives.
- [ ] Fewer than five suggestions are shown when evidence is insufficient.
- [ ] Repeated failed steps are avoided or explicitly justified.
- [ ] Citations and counts are present for every historical recommendation.

### Phase 4 — Model gateway, approvals, and closure

Tasks: local provider, optional cloud adapter and routing policy, read-only tool framework, approval gate, exact closure draft/review, export/manual submission path.

Acceptance criteria:

- [ ] Sensitive data remains local under the default policy.
- [ ] Modifying actions cannot run without explicit approval.
- [ ] Closure generation is blocked until confirmed success.
- [ ] Closure has exactly the three required headings and employee approval is recorded.

### Checkpoint B

- [ ] Evaluation set meets agreed Precision@5, citation coverage, closure factuality, and safety thresholds.
- [ ] Authorization leakage and approval bypass are zero in automated tests.
- [ ] Human review approves the investigation and closure UX.

### Phase 5 — ERP discovery implementation

Tasks: implement only the verified official API/delegated-auth connector if available; otherwise conduct a controlled browser integration proof of concept; add sync cursors, rate limits, and operational runbooks.

Acceptance criteria:

- [ ] Company browser/security policy explicitly permits the chosen integration.
- [ ] Connector behavior is proven against the actual ERP with test accounts/data.
- [ ] Missing-auth behavior gives the prescribed Edge sign-in instructions.
- [ ] No passwords, cookies, tokens, or MFA material are stored or extracted.
- [ ] Rollback/manual mode is documented.

### Phase 6 — Hardening and release

Tasks: performance/load tests, backup/recovery drills, accessibility review, security review, monitoring dashboards, staged pilot, support documentation, and production readiness review.

Acceptance criteria:

- [ ] Backup restore and sync recovery are demonstrated.
- [ ] SLOs, alert thresholds, and incident runbooks are documented.
- [ ] Pilot feedback is incorporated without weakening authorization or approval controls.
- [ ] Release owner signs off on open risks and unresolved limitations.

## 17. Verification strategy

Every implementation task follows **inspect → plan → implement → test → debug → verify**. The coding agent must:

- Read this plan and relevant existing files before changing anything.
- Work in small vertical slices with tests and a checkpoint every 2–3 tasks.
- Treat proposals as unvalidated until evidence confirms them.
- Never claim an integration works without a reproducible test against the actual approved environment.
- Report failures, skipped tests, assumptions, and remaining risks plainly.
- Never weaken an authorization, approval, audit, or credential-safety test to make a build green.
- Keep changes scoped, reversible, and documented with migrations/ADRs where appropriate.

Test layers: unit tests for parsing/ranking/policy; contract tests for API schemas/connectors; integration tests for database/jobs; end-to-end tests for employee investigation and closure review; adversarial security tests; evaluation tests for retrieval/recommendations/closure; browser tests only after an approved browser integration exists.

## 18. Backup, recovery, and operations

Back up PostgreSQL data, migration state, policy configuration, evaluation fixtures, and audit records according to the approved retention policy. Do not back up credentials, tokens, browser profiles, or transient sensitive model prompts unless explicitly approved and protected. Define RPO/RTO during discovery, test restore into an isolated environment, and document replay of interrupted imports/syncs. On ERP outage, continue local read-only investigation while clearly labeling data stale and disable submission until the connector is healthy.

## 19. Risk register

| Risk | Impact | Mitigation / decision trigger |
|---|---|---|
| ERP has no supported API | High | Prefer official API; otherwise policy-approved browser POC; retain manual/mock mode |
| Browser integration prohibited or unstable | High | Verify policy early; do not ship unsupported automation; use manual sign-in/export fallback |
| Ticket ACLs are incomplete in exports | High | Quarantine or restrict scope until authorization mapping is verified |
| Legacy schemas drift | Medium | Versioned mappings, quarantine, import reports, fixture matrix |
| Similarity search recommends unsafe/wrong steps | High | Evidence labels, reranking, approval gates, evaluation and human review |
| Prompt injection causes tool misuse | High | Untrusted-data handling, tool allowlists, policy outside model, adversarial tests |
| Cloud routing leaks sensitive data | High | Local default, classification/redaction, explicit opt-in provider policy |
| Local hardware insufficient | Medium | Benchmark models early; reduce context, use approved cloud only where policy permits |
| Stale cache causes misleading advice | High | Freshness UI, on-demand refresh, conservative stale behavior, provenance |
| Model/vendor changes regress quality | Medium | Provider abstraction, pinned versions, regression eval set, model metadata |
| Audit volume or PII grows too large | Medium | Minimized structured events, retention policy, access controls, redaction |

## 20. Unresolved discovery checklist

These must be answered before committing to ERP/browser implementation:

- What ERP/helpdesk platform and version are used?
- Is there an official API, delegated OAuth/OIDC flow, webhook, export format, or supported integration?
- What are the exact ticket fields, statuses, assignment rules, comments, attachments, and closure fields?
- How is employee authorization represented and enforced, including teams, escalations, and historical tickets?
- What Microsoft 365 tenant/app-registration and browser policies apply?
- Is an Edge companion/extension, native messaging, or browser automation allowed?
- What behavior is observed when Edge is signed out, MFA is required, sessions expire, or multiple ERP tabs exist?
- What legacy Excel/CSV samples, volumes, encoding variants, and retention rules exist?
- What internal documents are in scope, and how are their ACLs maintained?
- Which read-only diagnostics are allowed, and which modifying actions require approval?
- What local hardware, model licenses, network restrictions, and inference budgets are available?
- What are the support job description, role boundaries, escalation rules, and success criteria?
- What are the approved cloud providers, data residency requirements, retention limits, and web research policy?
- What RPO/RTO, SLO, audit retention, and incident response requirements apply?

## Definition of done

The project is not complete until the selected release phase has passed its acceptance criteria, evidence and freshness are visible, authorization and approval controls are tested, the evaluation thresholds are agreed and met, operational recovery is demonstrated, open risks are owned, and the implementation team can explain which ERP capabilities are verified versus still assumed.
