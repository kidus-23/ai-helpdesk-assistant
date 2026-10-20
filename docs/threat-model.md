# Threat model

Scope: the assistant web app, API, ingestion jobs, retrieval layer, model
gateway, and connectors. The ERP and Microsoft 365 tenant are external
authorities, not assets we modify.

## Assets

- Authorized ticket text and metadata.
- Investigation state, approvals, and closure drafts.
- Audit events and policy decisions.
- User identity and role assignments (no credentials or tokens).

## Trust boundaries

1. Browser / employee → API: identity assertion and all typed commands.
2. API → datastore: authorization must be applied before any read.
3. Retrieval → untrusted ticket/document/web text: data only, never instructions.
4. Model gateway → local or cloud provider: data routing decision is external to the model.
5. Connector → ERP: capability-limited, approval-gated calls only.

## Threats and controls

| Threat | Control | Test |
| --- | --- | --- |
| Cross-user ticket disclosure | Per-request ACL check in service layer, filtered queries | `test_cross_user_access_denied` |
| Credential or token theft | No credential fields; no cookie/token extraction; delegated auth only | Source scan plus browser policy review |
| Prompt injection via ticket text | Delimiters, tool allowlists, external policy checks | `tests/security/test_prompt_injection.py` |
| Cloud data leakage | `local_sensitive` default, redaction, opt-in provider | `tests/security/test_routing.py` |
| Modifying action without approval | Approval record checked in service, not by model | `tests/security/test_approval_bypass.py` |
| Stale or misleading evidence | Provenance and freshness on every response | `tests/integration/test_freshness.py` |
| Malicious import file | Extension/size limits, parser isolation, quarantine | `tests/unit/test_importer.py` |
| Audit tampering | Append-only events, restricted endpoints | `tests/security/test_audit.py` |

## Residual risks for v0.1.0

- Development identity header is spoofable by design; blocked only when
  `APP_ENV=production`, and never exposed in the deployed compose profile.
- Local lexical retrieval is not a semantic embedding search. Ranking features
  are logged so the gap is measurable, not hidden.
- The mock connector cannot submit closures; the app exports a manual-entry
  draft and records that no ERP mutation occurred.
