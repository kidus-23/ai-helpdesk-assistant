# Deployment on free tiers

## What can be deployed today

The **mock + legacy import slice** is deployable now: ticket queue, search,
investigation timeline, approval gate, and the exact three-part closure with
manual export. The local provider is a stub, so no paid model is required.

Two things are **not** solved by a normal cloud deployment:

1. **Real authentication is not implemented.** `APP_ENV=production` currently
   refuses the development identity header. Keep `APP_ENV=development` and put
   an identity-aware proxy (**Cloudflare Access**, free up to 50 users) in front
   of the public URL. This is a prototype posture, not production auth.
2. **The ERP requires the employee's signed-in Microsoft Edge session.** A cloud
   host cannot see that session. Use the local Edge bridge described below.

## Option A — one Oracle Cloud Always Free VM (recommended)

Oracle's Always Free ARM instance (4 OCPU / 24 GB RAM) runs the complete stack
at **$0/month** with no sleep timeout.

1. Create an Oracle Cloud account and an ARM Ubuntu 24.04 instance.
2. Run `bash ops/oracle-cloud-init.sh` on the VM.
3. Edit `.env`:
   - `DATABASE_URL=postgresql+psycopg://helpdesk:<password>@postgres:5432/helpdesk`
   - `POSTGRES_PASSWORD=<same password>`
   - `NEXT_PUBLIC_API_BASE_URL=http://<vm-public-ip>:8000`
   - `APP_ENV=development` (prototype; protect with Cloudflare Access)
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
   reach them. Keep `APP_ENV=development` until real OIDC lands.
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

## Configuration map

| Variable | Local | Oracle VM | Managed free |
| --- | --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./data/helpdesk.db` | Postgres container | Supabase pooler URL |
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | `http://<ip>:8000` | Render URL |
| `ERP_CONNECTOR` | `mock` | `mock` or `edge_bridge` | `mock` or `edge_bridge` |
| `EDGE_CDP_URL` | `http://127.0.0.1:9222` | unused with bridge | unused with bridge |
| `EDGE_BRIDGE_URL` | unused | Cloudflare Tunnel URL | Cloudflare Tunnel URL |
| `APP_ENV` | `development` | `development` | `development` |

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
