# Operational targets (proposed, pending discovery)

These are proposals for the pilot, not agreed SLOs. D-018 must be answered
before they become commitments.

| Signal | Proposed target | Measured how |
| --- | --- | --- |
| API health availability | 99.5% during support hours | `/health` probe |
| Local search p95 | under 400 ms for up to 10k cached tickets | instrumented request timing |
| First useful evidence | under 30 s in the investigation UI | UI event timing |
| Sync duration | under 5 min for a full authorized scope | `sync_runs` start/finish |
| Approval bypass rate | zero | `tests/security/test_approval_bypass.py` |
| Authorization leakage | zero | cross-user negative tests |
| Closure heading compliance | 3 of 3, exact order | `tests/evaluation/test_closure_contract.py` |

## Observability

Structured audit events are persisted in `audit_events` with correlation IDs
propagated through `X-Correlation-Id`. Events cover authentication decisions,
ticket reads, searches, imports, sync runs, tool calls, approvals, and closure
actions. Event metadata is minimized: no raw ticket bodies, tokens, or secrets.

OpenTelemetry and Langfuse are proposed integrations. `ops/otel-collector-config.yaml`
is an example collector configuration; it is not enabled by default.

## Degraded mode

If the model provider is unavailable, investigation still returns
evidence-backed suggestions and a local generated fallback is labeled as such.
If the ERP connector is unhealthy, cached read-only investigation continues and
closure submission is replaced by manual export.
