# ADR 0005: Employee-attributed posting under explicit approval

Date: 2026-12-06. Status: accepted.

## Context

The ERP must be used through the employee's own account, and actions must be
posted as that employee. At the same time, the plan forbids unapproved ticket
mutations (§1, §12) and forbids inventing ERP endpoints or selectors (§20).

## Decision

- The assistant never signs in and never stores credentials. It uses the
  employee-controlled Edge session only after the employee has explicitly
  approved the specific action.
- Closure approval in the UI produces an `ActionApprovalContext` containing the
  approver's subject, decision, timestamp, scope, and source. The connector
  refuses to post without it.
- Posting selectors and the modifying capability live in the organization
  profile under `actions.post_closure`. They start disabled, unverified, and
  empty. Reads and writes remain fail-closed until a human verifies them.
- The action runs in the employee's browser context and submits through the
  configured fields. The audit event records `posted_as`, submission result,
  and the employee approval; never ticket content or credentials.
- If posting is disabled or fails, the assistant records the failure and falls
  back to the manual-entry export. It never retries automatically.

## Consequences

Actions are attributable to the employee because the employee explicitly
approved them — not because the assistant impersonates them. No organization
is locked into hardcoded selectors. Live posting cannot be claimed as working
until an authenticated Edge session and verified action selectors exist.
