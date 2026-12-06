# ERP and environment discovery report

Date: 2026-10-19. Owner: Kidus. Status: baseline, to be revisited before Phase 5.

This report separates what is known from what is assumed. Nothing in here grants
permission to implement an ERP call, browser selector, or authentication behavior
that is not marked **verified**.

## Verified facts

| ID | Fact | Source |
| --- | --- | --- |
| D-001 | The custom ERP/helpdesk assigns tickets automatically and remains the system of record. | Stakeholder interview notes, 2026-10-05 |
| D-002 | Historical tickets are available as manual Excel/CSV exports from the former Teams/Power Automate workflow. | Stakeholder interview notes, 2026-10-05 |
| D-003 | Employees work in Microsoft 365 and are expected to sign in to the ERP with their own account. | Stakeholder interview notes, 2026-10-05 |
| D-004 | Closure text must contain exactly three headings: Issue Identification Method, Problem Description, Solution Provided. | Written support procedure |
| D-005 | Passwords, cookies, tokens, and MFA material must never be captured or stored. | Security policy statement |

## Additional findings (2026-12-06)

| ID | Fact | Source |
| --- | --- | --- |
| D-019 | The ERP helpdesk is at `https://erp.mmcytech.com/app/hd-ticket`. | User-provided URL |
| D-020 | An unauthenticated request to that URL resolves to a page titled **“Medra - Login”**. | Direct HTTP fetch, 2026-12-06 |
| D-021 | The user requires Microsoft Edge for ERP access. | User instruction, 2026-12-06 |
| D-022 | Ticket fields, DOM selectors, list/detail navigation, and session behavior remain unknown. No signed-in Edge session was available for inspection. | Discovery attempt, 2026-12-06 |

The user asked for session cookies to be extracted and reused. That conflicts
with confirmed decision D-005 / plan §1 (“cookies, tokens … never stored,
extracted, or bypassed”) and §7/§12. No cookies were read. The equivalent
approved path — driving an already-signed-in Edge context over CDP and reading
DOM text only — is implemented in `services/connectors/edge.py`. It still needs
a user-started Edge debugging session before any live ticket can be observed.

## Open discovery items

| ID | Question | Why it blocks work | Owner / due |
| --- | --- | --- | --- |
| D-006 | Which ERP product/version is deployed? | Determines whether any API exists | Pending IT owner |
| D-007 | Is there an official API, delegated OAuth/OIDC flow, webhook, or documented export? | Blocks the official connector | Pending IT owner |
| D-008 | Exact ticket fields, statuses, assignment rules, comments, and closure fields | Blocks the normalization mapping | Pending ERP admin |
| D-009 | How authorization is represented (teams, escalations, historical tickets) | Blocks production ACL mapping | Pending ERP admin |
| D-010 | Microsoft 365 tenant ID, app registration, and consent policy | Blocks real sign-in | Pending identity team |
| D-011 | Whether an Edge extension, native messaging, or browser automation is allowed | Blocks browser connector | Pending security team |
| D-012 | Signed-out, MFA, session-expiry and multi-tab behavior in the ERP | Blocks reliable browser fallback | Pending security team |
| D-013 | Legacy export samples, volumes, encodings, and retention rules | Blocks import acceptance | Pending support lead |
| D-014 | Internal document inventory and ACL maintenance | Blocks internal RAG | Pending knowledge owner |
| D-015 | Which read-only diagnostics are allowed and which actions need approval | Blocks tool allowlist | Pending support lead |
| D-016 | Local hardware, model licenses, network limits, inference budget | Blocks model selection | Pending infrastructure |
| D-017 | Approved cloud providers, residency, and web research policy | Blocks cloud/web adapters | Pending security team |
| D-018 | RPO/RTO, SLO, audit retention, incident response requirements | Blocks release readiness | Pending operations |

## Decisions that follow from this report

- Implement only the mock and legacy-export paths until D-006 to D-012 are answered.
- Keep the identity layer behind a single dependency so the OIDC swap is local.
- Keep retrieval behind interfaces so a real embedding model can replace the
  lexical baseline without changing callers.
- Treat every ticket, document, and web string as untrusted data in the meantime.

## Evidence handling

Interview notes and exported samples are stored outside this repository. This
file records conclusions only; no ticket contents or credentials are copied here.
