# Assumptions and decisions log

Every entry is either verified (with evidence) or explicitly provisional. The
plan's rule is that no ERP endpoint, field, selector, or capability may be
implemented as fact before discovery confirms it.

| ID | Date | Statement | Status | Evidence / owner |
| --- | --- | --- | --- | --- |
| A-001 | 2026-10-12 | ERP remains system of record and assigns tickets | Verified (stakeholder statement) | PROJECT_PLAN.md §1 |
| A-002 | 2026-10-12 | Legacy exports arrive as Excel/CSV from the former Teams flow | Verified (stakeholder statement) | PROJECT_PLAN.md §1 |
| A-003 | 2026-10-12 | Microsoft 365 identity is the intended auth source | Provisional | Tenant/app registration not yet inspected |
| A-004 | 2026-10-12 | ERP exposes an official API with delegated auth | Unknown — do not implement | Discovery item D-002 |
| A-005 | 2026-10-12 | Edge session integration is permitted by policy | Unknown — do not implement | Discovery item D-006 |
| A-006 | 2026-10-12 | SQLite + local lexical retrieval are acceptable for the prototype | Provisional, this repo only | Chosen to make the slice runnable without infrastructure |
| A-007 | 2026-10-12 | Dev header identity is acceptable only outside production | Verified by construction | apps/api/app/auth.py guard rejects it when APP_ENV=production |
