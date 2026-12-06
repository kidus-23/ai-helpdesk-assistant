# ERP organization profiles

Each organization gets one JSON file in this directory. The assistant reads the
profile named by `ERP_PROFILE_PATH` (default: `config/erp_profiles/mmcytech.example.json`).
Copy the example, change `organization`, `base_url`, `auth_instructions`, and the
verified selectors, then point the environment variable at your file. Nothing
about the connector code is specific to one organization.

## Rules

- A profile contains **public configuration only**: URLs, selectors, field names,
  capability flags, and evidence notes. Never put cookies, tokens, passwords,
  API keys, or MFA material in a profile.
- Every selector starts empty and `verified: false`. The read connector refuses
  to run until a human has reviewed discovered selectors and set `verified: true`,
  `verified_at`, and `verified_by`. This enforces the plan's rule that no
  selector may be treated as fact before discovery.
- `capabilities.submit_closure` and `actions.post_closure` must stay disabled
  until a human has observed the real compose/submit flow. When enabled and
  verified, the assistant can post **as the employee** through their Edge
  session, but only after the employee explicitly approves that specific
  closure. The approval context (approver, decision, timestamp, scope) is
  passed to the connector and recorded in the audit stream.
- Posting without an approval record is rejected. Posting with missing or
  unverified selectors is rejected. Failures fall back to manual export.
- `auth_instructions` is what the UI shows when no signed-in session is found.

## Discovery workflow

1. Launch **Microsoft Edge** with a local debugging port using your own profile,
   and sign in to the ERP normally. The assistant connects over CDP to that
   already-authenticated context; it never reads cookies or tokens.
2. Call `POST /api/v1/erp/discover` as an admin. It reads the visible DOM only
   and returns a **draft** profile with candidate selectors and truncated text
   evidence.
3. A human reviews each selector against the live screen, edits the JSON file,
   and sets `verified: true` with a timestamp and reviewer name.
4. Restart the API and confirm `GET /api/v1/erp/status` reports a verified
   profile and a signed-in session before enabling the Edge connector.

## What is verified today

For `mmcytech.example.json`: the base URL was supplied by the user and an
unauthenticated request redirects to a page titled **Medra - Login** (observed
2026-12-06). Ticket fields and selectors are still unknown. No ERP ticket data
has been read.
