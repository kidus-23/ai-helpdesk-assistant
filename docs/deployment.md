# Deployment on free tiers

## What can be deployed today

The **mock + legacy import slice** is deployable now: ticket queue, search,
investigation timeline, approval gate, and the exact three-part closure with
manual export. The local provider is a stub, so no paid model is required.

Two things are **not** solved by a normal cloud deployment:

1. **Application authentication is required.** Deployed instances must run with
   `AUTH_ENABLED=true` and `DEMO_MODE=false`, with `AUTH_ISSUER_URL` and
   `AUTH_CLIENT_ID` configured for your tenant. The `X-Demo-User` header is a
   local-only shim that is disabled by default. An identity-aware proxy
   (**Cloudflare Access**, free up to 50 users) can add a second layer, but does
   not replace application authentication: it verifies the person, not the
   application role.
2. **The ERP requires the employee's signed-in Microsoft Edge session.** A cloud
   host cannot see that session. Use the local Edge bridge described below.

## Option A — one Oracle Cloud Always Free VM (recommended)

Oracle's Always Free ARM instance (A1.Flex, **2 OCPU / 12 GB RAM total** for an
Always Free tenancy) runs the complete stack at **$0/month** with no application
sleep timeout. Oracle may reclaim an idle Always Free VM if 95th-percentile CPU,
network and memory stay below 20% for 7 days, so keep light traffic or a ping
running. A1 capacity can be unavailable in some regions ("out of host capacity").

1. Create an Oracle Cloud account and an ARM Ubuntu 24.04 instance.
2. Run `bash ops/oracle-cloud-init.sh` on the VM.
3. Edit `.env`:
   - `DATABASE_URL=postgresql+psycopg://helpdesk:<password>@postgres:5432/helpdesk`
   - `POSTGRES_PASSWORD=<same password>`
   - `NEXT_PUBLIC_API_BASE_URL=http://<vm-public-ip>:8000`
   - `APP_ENV=production`, `AUTH_ENABLED=true`, `DEMO_MODE=false` and the
     tenant's `AUTH_ISSUER_URL` / `AUTH_CLIENT_ID`
4. `docker compose up -d --build`
5. Web: `http://<vm-public-ip>:3000`, API: `http://<vm-public-ip>:8000/health`.
6. Optional local model: `docker compose --profile local-llm up -d` then pull a
   small model such as `qwen2.5:0.5b`.

Everything is self-hosted: Postgres + pgvector, Redis, API, web, Ollama. The
`db/migrations/001_baseline.sql` file is applied on first Postgres start.

## Option B — managed free tiers

| Layer | Free service | Limit to know |
| --- | --- | --- |
| Web | Vercel Hobby | Commercial use not allowed on Hobby |
| API | Render free web service | Sleeps after inactivity, ~30s cold start |
| Database | Supabase Free Postgres | 500 MB; enable `vector` extension in SQL editor |
| Redis | Upstash Free | 10k commands/day (currently optional) |
| Access | Cloudflare Access | Free up to 50 users |
| Tunnel | Cloudflare Tunnel | Quick tunnel URLs are ephemeral |
| CI/CD | GitHub Actions | Free minutes for public repo |
| Domain | `*.vercel.app` / `*.onrender.com` | No paid domain needed |

Steps:

1. Create a Supabase project. In the SQL editor run
   `CREATE EXTENSION IF NOT EXISTS vector;` and the contents of
   `db/migrations/001_baseline.sql`.
2. Deploy the API from `ops/render.yaml`. Set `DATABASE_URL` in the Render
   dashboard to the Supabase pooler URL. Set `ERP_CONNECTOR=mock` initially.
3. Deploy `apps/web` to Vercel with root directory `apps/web` and
   `NEXT_PUBLIC_API_BASE_URL` pointing at the Render API.
4. Put both hosts behind Cloudflare Access with email OTP so only your team can
   reach them, and configure OIDC on the API (`AUTH_ENABLED=true`,
   `DEMO_MODE=false`). Do not rely on the proxy alone for application roles.
5. BYOK: each employee supplies their own key through `BYOK_API_KEY` in their
   own environment. It is never committed, logged, or sent to the browser.

## Live ERP: the local Edge bridge

The deployed API cannot read the employee's ERP session. Run a tiny bridge on
the employee's Windows machine that connects to their already-signed-in Edge
and exposes only the connector port:

```powershell
$env:BRIDGE_TOKEN = "<long random token>"
$env:PYTHONPATH = ".;packages/contracts;packages/policy;services"
python -m uvicorn ops.edge_bridge:app --host 127.0.0.1 --port 8787
```

Expose it with a free Cloudflare Tunnel:

```powershell
cloudflared tunnel --url http://localhost:8787
```

Then set on the deployed API:

```dotenv
ERP_CONNECTOR=edge_bridge
EDGE_BRIDGE_URL=https://<tunnel-host>
EDGE_BRIDGE_TOKEN=<same long random token>
```

The bridge never calls browser cookie/storage APIs and never reads
authorization headers. It only navigates in the existing Edge tab, reads DOM
text through verified selectors, and posts a closure when it receives an
approval context. The approval gate still runs in the deployed API.

For a stable tunnel URL use a named Cloudflare Tunnel with a free domain;
quick-tunnel URLs change between runs and require updating `EDGE_BRIDGE_URL`.

DOM selector discovery must run locally: `POST http://localhost:8787/discover`.
Review the draft, edit the org profile, set `verified: true`, and only then
enable reads. The deployed `POST /api/v1/erp/discover` deliberately refuses
when `ERP_CONNECTOR=edge_bridge`.

## Performance numbers

### Verified local baseline

Measured 2026-12-07 on this machine with uvicorn + SQLite, 20 timed requests
per endpoint after three warm-ups, loopback HTTP, seeded 10-ticket dataset:

| Endpoint | p50 | p95 | max |
| --- | --- | --- | --- |
| `GET /health` | 0.7 ms | 1.2 ms | 1.2 ms |
| `GET /api/v1/tickets` | 8.9 ms | 10.6 ms | 10.6 ms |
| `GET /api/v1/tickets/1` | 7.3 ms | 9.8 ms | 9.8 ms |
| `GET /api/v1/search?q=VPN-4042` | 9.5 ms | 14.1 ms | 14.1 ms |
| `GET /api/v1/investigations/{id}` | 4.7 ms | 6.7 ms | 6.7 ms |
| `POST /api/v1/investigations/{id}/ask` | 11.4 ms | 13.2 ms | 13.2 ms |

These are **Verified** for the local prototype only. They are not cloud numbers.

### Inferred A vs B

Derived from the verified local numbers plus the architectures and the documented
Render behavior. Treat as planning estimates, not measurements; measure once each
is deployed.

| Scenario | Option A: Oracle VM | Option B: Vercel + Render + Supabase |
| --- | --- | --- |
| Cold start after idle | None from the app; VM may be reclaimed if idle <20% for 7 days | **About 1 minute** after 15 minutes idle (Render documents this) |
| Warm ticket list, server-side | ~10–20 ms p50, ~20–40 ms p95 | ~40–90 ms p50, ~100–200 ms p95 (same region) |
| Cross-region database hop | Not applicable (local Postgres) | +100–250 ms if Supabase is in another region |
| Browser-to-server RTT | +20–60 ms same region, +150–250 ms far away | +20–60 ms to Vercel, API call adds another hop |
| First useful screen, warm | ~50–150 ms | ~100–300 ms same region, ~250–500 ms cross-region |
| `@ask` with local stub | ~15–30 ms server-side | ~50–120 ms same region, ~200–400 ms cross-region |
| `@ask` with BYOK | User's provider latency | User's provider latency; no assistant-side key |

### Making Option B smooth

1. **Keep the API warm.** Set the GitHub Actions secret `API_HEALTH_URL` to the
   deployed `/health` URL. `.github/workflows/keep-warm.yml` pings every 10
   minutes. Tradeoff: a Render Free service then runs almost all month and uses
   roughly 720–744 of the 750 included Free instance-hours. GitHub's scheduler
   can be delayed, so an occasional cold start is still possible. If you do not
   set the secret, expect the documented ~1 minute wake-up after 15 minutes idle.
2. **Co-locate the database.** Put Supabase in the same region as Render
   (Oregon, Frankfurt or Singapore) and use the pooler connection string. This
   is the single biggest warm-latency lever.
3. **Keep the model local.** The default stub adds no network hop; BYOK adds your
   provider's latency and must stay opt-in.
4. **Bridge cost.** With `edge_bridge`, add tunnel RTT (~20–100 ms) and DOM read
   time. Use a named tunnel near the user for consistent latency.
5. **Avoid unpaginated lists.** The current queue renders every ticket; keep the
   scoped set under ~50 until pagination is added.

## Configuration map

| Variable | Local | Oracle VM | Managed free |
| --- | --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./data/helpdesk.db` | Postgres container | Supabase pooler URL |
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | `http://<ip>:8000` | Render URL |
| `ERP_CONNECTOR` | `mock` | `mock` or `edge_bridge` | `mock` or `edge_bridge` |
| `EDGE_CDP_URL` | `http://127.0.0.1:9222` | unused with bridge | unused with bridge |
| `EDGE_BRIDGE_URL` | unused | Cloudflare Tunnel URL | Cloudflare Tunnel URL |
| `APP_ENV` / `AUTH_ENABLED` / `DEMO_MODE` | `development` / `false` / `true` (local only) | `production` / `true` / `false` | `production` / `true` / `false` |

## Cost and honest limits

Total advertised cost: **$0/month** in all three options within the listed
free limits. Oracle verification may require a card but is not charged.

- Render free services sleep; first request after idle is slow.
- Supabase free database is 500 MB; the prototype stores audit events, so add
  retention before real volume.
- Cloudflare quick tunnels are ephemeral; named tunnels need a domain (a free
  domain plus free Cloudflare account still costs $0).
- No real M365 OIDC, no browser-policy approval, and no live ERP observation
  have been completed. This is a prototype deployment, not a production release.
- No load test has been run; latency targets in `docs/operations.md` are proposals.
