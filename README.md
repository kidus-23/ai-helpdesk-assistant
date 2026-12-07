# AI Helpdesk Assistant

A permission-aware ticket intelligence layer for assigned IT Support employees. The
existing ERP/helpdesk remains the system of record; this application only reads
authorized ticket context, investigates with cited evidence, and prepares an
employee-approved closure.

> **Status: v0.1.0 — local prototype, complete at the mock/legacy scope.**
> Authentication is a clearly labelled development shim, the datastore is SQLite,
> retrieval is a lexical baseline, and the ERP is a deterministic mock connector.
> See [PROJECT_PLAN.md](PROJECT_PLAN.md) for the full proposal,
> [docs/discovery-report.md](docs/discovery-report.md) for what is verified versus
> unknown, [docs/evaluation.md](docs/evaluation.md) for measured baselines, and
> [docs/discovery-followups.md](docs/discovery-followups.md) for Phase 5 blockers.

## Next iteration: configurable ERP and BYOK

- `config/erp_profiles/` holds one editable JSON profile per organization. The
  example for MMCY records the supplied URL and the observed Medra login page,
  but its selectors are intentionally empty and `verified: false`.
- `services/connectors/edge.py` reads tickets from an employee-controlled,
  already-signed-in Microsoft Edge session over CDP. It never reads cookies,
  tokens, storage, or authorization headers. Missing session returns typed
  `AUTHENTICATION_REQUIRED` with Edge sign-in instructions.
- `POST /api/v1/erp/discover` proposes selectors from visible DOM text as an
  unverified draft; a human must review and verify them before reads are enabled.
- Prompt guardrails block key/credential requests, cross-user or audit-data
  requests, prompt-injection instructions, and unrelated questions before any
  model is called. Evidence is re-checked against the employee's ACL, untrusted
  text is delimited and redacted, and model output is sanitized.
- Employee-attributed posting is available but disabled by default. After the
  employee approves a closure, the assistant passes an approval context to the
  Edge connector and posts through the employee's own session using selectors
  from the org profile. No approval, no post; unverified action, no post.
- Bring-your-own-key AI is opt-in via `DATA_ROUTING_POLICY=byok_optin`,
  `BYOK_PROVIDER_ENABLED=true`, and environment-only key/config values. The
  local provider remains the default.

Assistant sign-in is Microsoft 365 OIDC with PKCE; the ERP login stays in the
employee's own Edge session. Sensitive text fields use AES-GCM encryption at
rest and all public traffic is HTTPS with HSTS. See
`docs/security-and-identity.md` and `docs/adr/0007-identity-and-encryption.md`.

Live ERP discovery is **not yet verified**: no signed-in Edge session was
available. See `docs/discovery-report.md` and `docs/adr/0004-*.md`.

## What works today

- Authorized ticket queue and detail views with provenance and freshness badges.
- Deterministic mock ERP connector with declared read/modify capabilities.
- Legacy CSV/TSV/XLSX/XLS import with row-level validation, quarantine, and
  idempotent re-imports.
- Local lexical search with authorization filtering, same-user-first ordering,
  ranked evidence cards, and logged ranking features.
- Investigation state machine with attempted/failed step memory and an explicit
  approval gate for modifying actions.
- Local-first model gateway stub; cloud routing is disabled by default.
- Exact three-section closure draft, employee review/edit, and manual export.
- Append-only audit events with correlation IDs.
- Next.js investigation console with keyboard-accessible navigation.

## Quickstart

```bash
python -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# API (SQLite dev database is created and seeded on first run)
uvicorn apps.api.app.main:app --reload --port 8000

# Web
cd apps/web
npm install
npm run dev                   # http://localhost:3000
```

Open `http://localhost:3000`. The development identity switcher in the header
lets you act as `kidus` (employee), `maya` (employee, different assignment), or
`admin` (support lead). Every API request carries `X-Demo-User`; the real
Microsoft 365 OIDC flow replaces this after discovery.

## Tests

```bash
pytest tests apps/api/tests -q                     # backend + contract/security
cd apps/web && npm test -- --run                   # component tests
cd apps/web && npm run build                       # type + production build
```

## Layout

| Path | Purpose |
| --- | --- |
| `apps/api` | FastAPI service, auth guards, routers |
| `apps/web` | Next.js investigation console |
| `packages/contracts` | Shared Pydantic request/response schemas |
| `packages/policy` | RBAC matrix, routing and freshness policy |
| `services/*` | Ingestion, investigation, retrieval, connectors, model gateway |
| `db/migrations` | SQL migration baseline (SQLite dev, PostgreSQL target) |
| `docs` | Discovery report, ADRs, design notes, runbooks |
| `tests` | Unit, integration, contract, security, evaluation suites |

## Safety boundaries

No passwords, cookies, tokens, or MFA material are read or stored. Browser
integration and official ERP API work are deliberately deferred until company
policy and ERP behavior are verified. Modifying actions cannot run without an
explicit employee approval record, and closure submission is unavailable in the
mock connector — the app exports a manual-entry draft instead.

## License

Internal prototype. Not for production use until the Phase 5/6 acceptance
criteria in the project plan are met.
