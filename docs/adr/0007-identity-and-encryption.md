# ADR 0007: Microsoft 365 identity, transport security and field encryption

Date: 2026-12-07. Status: accepted.

## Context

Employees must sign in to the assistant with their Microsoft 365 account, data
must be encrypted in transit and at rest, and the ERP session must remain under
the employee's control. The plan forbids extracting cookies, tokens, or MFA
material and requires least privilege plus explicit approval for mutations.

## Decision

1. **Two identities, deliberately separate.**
   - Assistant identity: Microsoft 365 OIDC with PKCE from a public SPA client.
     The browser stores only the ID token in `sessionStorage`; no client secret
     exists in the frontend. The API verifies signature, audience, issuer and
     expiry against the tenant JWKS and maps `roles`/`teams` claims to RBAC.
   - ERP identity: the employee signs in to the ERP themselves in Microsoft
     Edge. The assistant uses that already-authenticated context through the
     local bridge and never reads cookies, tokens, storage, or headers.
2. **Transport.** All public traffic terminates TLS at Vercel, Render,
   Cloudflare or the VM reverse proxy. The API emits HSTS, nosniff, frame-deny,
   referrer and permissions headers, and `Cache-Control: no-store`. The local
   bridge is bound to localhost and exposed only through an authenticated
   Cloudflare Tunnel with a bearer token.
3. **At rest.** Platform databases encrypt disks by default (Supabase, Render,
   Oracle Block Volume). In addition, sensitive text fields are encrypted in
   the application with AES-GCM before they reach the database: ticket and
   event text, suggestion evidence excerpts, step outcomes, and the three
   closure sections. Keys come only from `FIELD_ENCRYPTION_KEY` or
   `FIELD_ENCRYPTION_KEYS` in the environment/secret manager. Ciphertext is
   prefixed `enc:v1:<key-id>:` and authenticated; tampering fails closed.
   Legacy plaintext remains readable for migration.

## Consequences

A database snapshot without the key exposes no ticket or closure text. A stolen
ID token alone cannot authorize an ERP mutation — the approval gate and the
employee-controlled session are still required. Rotation works by adding a new
key id to `FIELD_ENCRYPTION_KEYS` and setting `FIELD_ENCRYPTION_KEY_ID`.

Not covered: low-cardinality metadata (`raw_fields`, audit metadata), the
browser profile, and the ERP login itself. Real delegated ERP authentication
would require an official API or a policy-approved browser integration, neither
of which has been verified.
