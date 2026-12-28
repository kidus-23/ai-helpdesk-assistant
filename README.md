# AI Helpdesk Assistant

A small web app that helps an assigned IT support employee investigate a ticket before closing it. The ERP keeps assigning tickets and stays the system of record. This app sits beside it. It shows the tickets you are allowed to see, finds earlier cases with the same error, keeps a record of what you tried, and writes a closure draft with the three headings your team requires.

The mock ERP and the legacy file import work end to end. The real ERP connector is written but unverified, because no signed-in Edge session was available while I built this. Wherever the code needed an ERP fact I did not have, I left a blank in a configuration file instead of guessing.

## Why I built it

Support engineers solve the same classes of problem repeatedly. The useful evidence is usually scattered across old tickets, a spreadsheet someone exported last quarter, and a document in SharePoint. Opening the ERP for every check is slow, and copying ticket text into a general chat tool is a data leak waiting to happen.

I wanted a workbench that starts with the employee's own history, then widens to similar tickets across the organisation, shows where each suggestion came from, and refuses to act without a clear approval. It also had to be small enough to run on a laptop and cheap enough to deploy for nothing.

The original plan is in [PROJECT_PLAN.md](PROJECT_PLAN.md). It is explicit about what may not be invented: no ERP endpoint, field, selector, or browser capability until someone verifies it. That rule shaped most of the design. The repository now holds 74 commits made between 12 October and 7 December 2026, with reviews on six pull requests. The later work was committed directly to `main`.

## Screenshots

These were taken from the production build with the seeded mock tickets.

### Ticket queue

![Assigned ticket queue](docs/screenshots/01-ticket-queue.png)

The left rail holds the employee's assigned tickets. Each row carries priority, freshness, status and source type. The right side explains what the list contains and why scope is enforced per request.

### Ticket detail

![Ticket detail with recorded problem](docs/screenshots/02-ticket-detail.png)

The recorded problem sits on a paper-coloured panel to separate source text from anything the assistant says. The line below it shows source, cache time and the authorization decision.

### Investigation workspace

![Investigation with ranked evidence and step timeline](docs/screenshots/03-investigation.png)

Suggestions are ranked, labelled by origin, and backed by quoted evidence. The step timeline keeps what worked and what failed. The question box only answers questions about this ticket.

### Closure review

![Closure review with three required sections](docs/screenshots/04-closure-review.png)

The draft has exactly the three required headings. The employee can edit the text, copy it, or open the manual-entry export. Approval is recorded before any connector is called.

### Search evidence

![Local search results with ranking features](docs/screenshots/05-search-evidence.png)

Search shows the features behind each rank. When there is not enough evidence, it says so instead of padding the list.

### Import console

![Admin import console](docs/screenshots/06-imports-admin.png)

An admin uploads a legacy export and sees imported, skipped and quarantined counts. Rows without a resolvable owner are quarantined, not silently turned into tickets.

### Mobile layout

![Ticket queue at 390 pixels](docs/screenshots/07-mobile-queue.png)

Below 900 pixels the rail moves above the canvas. The amber focus ring and 44-pixel targets stay in place.

## What happens in a normal session

1. You sign in to the assistant with Microsoft 365, or pick a demo identity when running locally.
2. The API resolves your roles and then queries only tickets granted to you or your team.
3. You open a ticket and see its recorded text, source, cache time and freshness.
4. You start an investigation. The assistant searches your own history first, then authorised similar tickets, then internal text if any is configured.
5. It proposes steps with citations. Generated alternatives are labelled and carry lower confidence.
6. Read-only diagnostics run immediately. A modifying step waits for your explicit approval, with the approver and timestamp recorded.
7. After you confirm success, the app generates the three-section closure. You review and approve it. The mock connector cannot write to an ERP, so you get a manual-entry export.

## Running it locally

You need Python 3.12, Node 20 and npm. From the repository root:

```powershell
python -m venv .venv
. .venv\Scripts\Activate.ps1
pip install -r requirements.txt

$env:PYTHONPATH = ".;packages/contracts;packages/policy;services;apps/api"
$env:DEMO_MODE = "true"
$env:FIELD_ENCRYPTION_KEY = "<base64 of 32 random bytes>"
python -m uvicorn apps.api.app.main:app --reload --port 8000
```

On macOS or Linux, use `source .venv/bin/activate`, `export PYTHONPATH=".:packages/contracts:packages/policy:services:apps/api"` and `export DEMO_MODE=true`. Set `FIELD_ENCRYPTION_KEY` with `export` instead of `$env:`. Generate a key once and reuse it for the same local database:

```bash
python -c "import os,base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

In a second terminal:

```bash
cd apps/web
npm ci
npm run dev
```

Open `http://localhost:3000`. The header switcher offers `kidus` and `maya`, two employees with different ticket scopes, and `admin`, who can import files and read audit views. Demo sign-in requires `DEMO_MODE=true` on the local API. For Microsoft sign-in, disable demo mode and set `AUTH_ENABLED=true` with the Microsoft app registration values.

Run the checks with:

```bash
python -m pytest
cd apps/web
npm test -- --run
npm run lint
npm run build
```

For the full local demo stack in containers, copy `.env.example` to `.env`, fill in the local secrets, set `DEMO_MODE=true` and `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`, then run `docker compose up -d --build`. See [docs/runbooks/local-development.md](docs/runbooks/local-development.md).

## How it was built

The work happened in visible slices, with tests before the next slice started.

| Dates | What landed |
| --- | --- |
| 12 to 16 October 2026 | Repository, project plan, README, CI, environment template, assumptions log. |
| 19 to 23 October | Discovery report, threat model, three ADRs, shared schemas, RBAC and freshness policy. |
| 26 to 30 October | FastAPI app, database schema, development identity, mock connector, cross-user access tests. |
| 2 to 6 November | Ticket list and detail API, Next.js console, provenance and freshness presentation. |
| 9 to 13 November | Legacy import, row quarantine, idempotency, admin import screen. |
| 16 to 20 November | Ranked local search, sync jobs, evidence cards, cache status. |
| 23 to 27 November | Investigation state machine, failed-step memory, tool allowlist, approval gate, local model gateway. |
| 30 November to 5 December | Closure generation, review and manual export, runbooks, evaluation baseline, `v0.1.0` tag. |
| 6 to 7 December | Merged review PRs, org profiles, Edge bridge, UI polish, free deployment config, OIDC, field encryption, screenshots. |

Each phase has an entry in [docs/adr](docs/adr). ADR 0001 explains why SQLite and a lexical baseline were chosen so the first slice could run without infrastructure. ADR 0003 records why browser integration was deferred. ADR 0004 reverses that decision in a controlled way: the connector uses an employee-controlled Edge session and still refuses to run until a human verifies its selectors. ADR 0005 covers posting as the employee under an explicit approval record. ADR 0006 covers the prompt guardrails. ADR 0007 covers identity and encryption.

The commit history is part of the deliverable. Messages describe what changed in each block, reviews were posted on the pull requests, and small follow-up fixes were committed afterwards. That is deliberate. It makes the order of decisions visible.

The ERP layer is configuration, not code. A JSON profile in `config/erp_profiles` holds the URLs, selectors, ticket-id pattern, status words, date format, spreadsheet column aliases and field mapping. Two examples ship with the repo: one for MMCY and one synthetic organisation with different identifiers and column names. Set `ERP_PROFILE_PATH` to switch. Directory role names are mapped with `AUTH_ROLE_MAP`, `AUTH_ROLES_CLAIM` and `AUTH_TEAMS_CLAIM`. See ADR 0008 and the profile README.

## Deployment without a bill

The managed free path uses Vercel for the web app, Render for the API, Supabase for Postgres, and Cloudflare Access and Tunnel for identity and the local Edge bridge. A scheduled GitHub Actions workflow pings `/health` every ten minutes to reduce Render's cold starts. The tradeoff and the timings are in [docs/deployment.md](docs/deployment.md).

A single Oracle Always Free ARM VM is the alternative when a cold start after idle is unacceptable. It runs the same Compose file with Postgres, Redis and the API on one host. Both options stay inside their free limits only while traffic stays low.

## Safety and data

Assistant sign-in uses Microsoft 365 OIDC with PKCE. The ERP login stays in the employee's Edge browser. The app never reads cookies, tokens, MFA material, or authorization headers from that session. Sensitive text is encrypted with AES-GCM before it reaches the database, keys live only in the environment, and tampered ciphertext fails closed. Public traffic uses HTTPS with HSTS and hardening headers. The details are in [docs/security-and-identity.md](docs/security-and-identity.md).

## Known limits

- No live ERP ticket has been read. Selectors and the modifying action stay unverified until someone signs in and reviews the discovery draft.
- Real OIDC needs an app registration and tenant values. Until those exist the app runs with development identities.
- Retrieval is a lexical baseline, not a semantic embedding model. The ranking features are logged so the gap is visible.
- Lists are unpaginated. Keep the scoped set under about fifty tickets until pagination is added.
- Cloud model routing and web research are disabled by default. BYOK is opt-in and uses the employee's own key.
- No load test has been run. Latency figures in the operations notes are proposals.

## Repository map

| Path | Purpose |
| --- | --- |
| `apps/api` | FastAPI service, auth guards, OIDC verification, routers, serializers. |
| `apps/web` | Next.js console, PKCE sign-in, investigation and closure screens. |
| `packages/contracts` | Shared Pydantic request and response schemas. |
| `packages/policy` | RBAC matrix, data routing and freshness rules. |
| `services/connectors` | Mock, Edge session, Edge bridge, discovery and org profiles. |
| `services/ingestion` | Legacy import, sync and normalisation. |
| `services/investigation` | State machine, orchestration, approvals, closure, guardrails. |
| `services/retrieval` | Lexical scoring and evidence cards. |
| `services/model_gateway` | Local stub, BYOK adapter, prompt guard. |
| `services/security` | AES-GCM field encryption. |
| `config/erp_profiles` | One editable JSON profile per organisation. |
| `db/migrations` | PostgreSQL baseline SQL. |
| `ops` | Dockerfiles, Render blueprint, Edge bridge, deployment script. |
| `tests` | Unit, integration, contract, evaluation and security suites. |
| `docs` | Discovery notes, ADRs, runbooks, design and deployment guides. |

## Documentation index

- [Project plan](PROJECT_PLAN.md)
- [Discovery report](docs/discovery-report.md) and [open discovery items](docs/discovery-followups.md)
- [Threat model](docs/threat-model.md)
- [Identity and encryption](docs/security-and-identity.md)
- [Deployment on free tiers](docs/deployment.md)
- [Interface design notes](docs/DESIGN.md)
- [Evaluation baseline](docs/evaluation.md)
- [Operations and SLO proposals](docs/operations.md)
- [Architecture decisions](docs/adr)

Internal prototype. Do not treat it as a production release until the Phase 5 and 6 acceptance criteria in the project plan are met.
