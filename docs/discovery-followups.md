# Discovery follow-ups before Phase 5

Carried from `docs/discovery-report.md` and the plan's unresolved checklist.
No implementation may assume an answer that is not marked verified here.

1. Identify the ERP product and version. Ask the IT owner for a screenshot of
   the helpdesk about page and the support contract.
2. Ask for API documentation or a delegated OAuth/OIDC registration. If none
   exists, retain manual/mock mode; do not reverse-engineer selectors.
3. Obtain a sanitized export with real headers and exact field semantics.
4. Confirm how authorization is represented, including team access and
   historical tickets owned by another employee.
5. Confirm Microsoft 365 tenant, app registration, and consent policy.
6. Get written security policy on Edge extensions, native messaging, and
   browser automation before any connector proof of concept.
7. Observe signed-out, MFA, expired-session, and multi-tab behavior with a test
   account if browser integration is approved.
8. Inventory internal documents and their ACL owners.
9. Get a written list of allowed read-only diagnostics and actions requiring
   approval.
10. Benchmark local hardware for the intended model and record an inference
    budget.
11. Confirm approved cloud providers, data residency, and web research policy.
12. Agree RPO/RTO, SLO, audit retention, and incident response requirements.

Until these are answered, the release remains at the mock/legacy scope and all
live-integration claims are explicitly unverified.
