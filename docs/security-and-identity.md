# Sign-in and data protection

## How sign-in works

There are **two separate logins**, and keeping them apart is the security model:

1. **Assistant sign-in (Microsoft 365 OIDC).** The web app is a public SPA
   client using Authorization Code + PKCE. It generates a random verifier,
   sends its SHA-256 challenge to Microsoft, and exchanges the returned code at
   the token endpoint. The ID token is kept in `sessionStorage` only and sent as
   `Authorization: Bearer …` to the API. The API verifies the signature against
   the tenant's JWKS, plus audience, issuer and expiry, then maps `roles` and
   `teams` claims to its RBAC model.
2. **ERP sign-in (Microsoft Edge).** You sign in to the ERP yourself, in Edge,
   exactly as you do today. The assistant does not sign in for you and never
   reads cookies, tokens, MFA material, or authorization headers. The local
   bridge reads visible ticket text from that session only after the assistant
   has an approved request.

This means a compromised assistant token still cannot silently post to the ERP:
the closure approval gate and the employee-controlled Edge session both remain.

## App registration checklist

- Register a **Single-page application** redirect URI:
  `https://<your-web-host>/auth/callback`.
- Enable ID tokens. No client secret is used anywhere in the frontend.
- Set `NEXT_PUBLIC_AUTH_CLIENT_ID` in the web deployment and `AUTH_CLIENT_ID`
  on the API to the same application ID.
- Set `AUTH_ISSUER_URL` to `https://login.microsoftonline.com/<tenant-id>/v2.0`
  and `NEXT_PUBLIC_AUTHORITY_TENANT` to the tenant id (or `common`).
- Set `AUTH_ENABLED=true` (or `APP_ENV=production`) on the API to require OIDC.
  Until then the development identity switcher remains available.
- Map your directory roles to `Employee`, `SupportLead`, or `Admin` in the
  app role claims. Unknown roles fall back to `employee` (least privilege).

## Encryption in transit

- Vercel, Render and Cloudflare provide managed TLS. The Oracle VM option
  should put the API and web behind an HTTPS reverse proxy.
- The API sends `Strict-Transport-Security: max-age=31536000; includeSubDomains`,
  `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy` and
  `Cache-Control: no-store` on every response.
- The Edge bridge binds to `127.0.0.1`, requires `X-Bridge-Token`, and is
  exposed through a Cloudflare Tunnel. Do not publish port 8787 directly.

## Encryption at rest

Platform disk encryption covers the database. Application-layer AES-GCM adds a
second layer for the fields that matter most:

| Field | Stored as |
| --- | --- |
| `tickets.description` | AES-GCM ciphertext |
| `ticket_events.text` | AES-GCM ciphertext |
| `suggestion_evidence.excerpt` | AES-GCM ciphertext |
| `investigation_steps.outcome` | AES-GCM ciphertext |
| `closure_drafts` three sections | AES-GCM ciphertext |

Ciphertext format: `enc:v1:<key-id>:<base64url(nonce + ciphertext + tag)>`.
Decryption authenticates the tag; tampered values raise `FIELD_DECRYPTION_FAILED`
and are never returned. Values without the prefix are treated as legacy
plaintext so existing rows remain readable during migration.

Generate a key with:

```bash
python -c "import os,base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

Set `FIELD_ENCRYPTION_KEY` to that value, or for rotation set
`FIELD_ENCRYPTION_KEYS='{"default":"<old>","2026-12":"<new>"}'` and
`FIELD_ENCRYPTION_KEY_ID=2026-12`. Old rows keep decrypting with their own key
id. Store keys in a secret manager, never in `.env` committed to git, profiles,
logs, or audit events.

## What is not covered

- `raw_fields` and audit metadata hold low-cardinality, minimized values only.
- The Microsoft Edge browser profile and ERP login are outside the assistant.
- No official ERP API or delegated ERP authorization has been discovered or
  approved, so posting still goes through the explicit employee approval gate.
- Backups must be encrypted by the hosting platform; `docs/runbooks/backup-recovery.md`
  covers what to include and what to exclude.

## Verification

`tests/security/test_oidc.py`, `test_encryption.py`, `test_transport_headers.py`,
`test_employee_attributed_posting.py` and `test_prompt_guard.py` cover token
verification and role mapping, ciphertext-at-rest and tamper rejection, security
headers, approval-gated posting, and prompt scope blocking.
