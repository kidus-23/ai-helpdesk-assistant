# Runbook: local development

1. Create and activate a Python 3.12 virtual environment, then
   `pip install -r requirements.txt`.
2. Copy `.env.example` to `.env` and replace placeholders only for local values.
   Never commit `.env`.
3. Start the API: `uvicorn apps.api.app.main:app --reload --port 8000`. The SQLite
   store is created at `data/helpdesk.db` and seeded with deterministic mock
   tickets on first start.
4. In `apps/web`, run `npm install` then `npm run dev`. Open `http://localhost:3000`.
5. Use the identity switcher in the header (`kidus`, `maya`, `admin`). All API
   calls carry `X-Demo-User`; this shim is refused when `APP_ENV=production`.
6. Import `db/seed/legacy_sample.csv` through Imports as `admin` to see the
   quarantine flow. Re-uploading the same bytes is a no-op.
7. Open a ticket, use the Investigate tab, record a step, confirm success, then
   review and approve the closure. Approval exports a manual-entry draft because
   the mock connector cannot write to an ERP.

## Verification before a change is called done

```bash
pytest -q
cd apps/web && npm run lint && npm test -- --run && npm run build
```

Both commands must pass. Never weaken an authorization, approval, or
credential-safety test to make the suite green.
