# Runbook: local development

1. Follow the [native setup in the README](../../README.md#running-it-locally)
   for PowerShell or macOS/Linux. Set `PYTHONPATH`, `DEMO_MODE=true` and
   `FIELD_ENCRYPTION_KEY` in the API terminal before starting Uvicorn.
2. For Docker Compose, copy `.env.example` to `.env` and use the local demo
   settings in the README. Never commit `.env`.
3. The native API seeds the SQLite store at `data/helpdesk.db` on first start.
4. For native setup, run `npm ci` then `npm run dev` in `apps/web`.
   Open `http://localhost:3000`.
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
