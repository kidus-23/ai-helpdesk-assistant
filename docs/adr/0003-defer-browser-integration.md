# ADR 0003: Defer browser integration

Date: 2026-10-22. Status: accepted.

## Context

Current tickets can only be read from the employee's authenticated ERP session.
The plan permits a later Edge companion integration, but company browser policy
and actual ERP behavior are unverified (D-011, D-012).

## Decision

No browser automation, extension, native messaging, cookie access, or token
extraction is implemented in v0.1.0. The connector protocol has a typed
`AUTHENTICATION_REQUIRED` result reserved for a future adapter, and the UI
already has the sign-in instruction state. The mock connector supplies current
tickets for development and testing.

## Consequences

The assistant cannot yet read live ERP tickets. That limitation is shown in the
UI and documentation rather than worked around. Any future adapter needs a
policy review, a controlled proof of concept with a test account, and its own
ADR before it is enabled.
