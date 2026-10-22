# ADR 0002: Local-first model routing

Date: 2026-10-21. Status: accepted for v0.1.0.

## Context

Ticket text contains support-sensitive information. Cloud model routing is
optional and must be explicitly approved.

## Decision

The model gateway resolves a routing decision outside the model. With
`DATA_ROUTING_POLICY=local_sensitive` and `CLOUD_MODEL_ENABLED=false`, any
request classified as sensitive goes to the local provider only. The stub local
provider performs no network calls and produces deterministic text from supplied
evidence. A cloud adapter exists only as a disabled interface.

## Consequences

No ticket content leaves the process in the prototype. Every generation event
records provider, model, policy version, and redaction decision in the audit
stream. Enabling a cloud provider requires D-017 to be answered and a new ADR.
