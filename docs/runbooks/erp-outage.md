# Runbook: ERP unavailable or session missing

The prototype uses a mock connector, so this runbook describes the behavior the
real connector must preserve.

1. Local investigation continues on cached tickets. Freshness badges show
   `stale` when the cache exceeds the configured age; never present stale data
   as current ERP state.
2. Disable closure submission when the connector reports unhealthy. The closure
   review screen still offers a manual-entry export and records that no ERP
   mutation occurred.
3. If a future browser connector reports `AUTHENTICATION_REQUIRED`, show the
   prescribed instruction: open Microsoft Edge, navigate to the ERP helpdesk,
   sign in normally, return, and retry. The assistant never signs in for the
   employee and never reads cookies, tokens, or MFA material.
4. Record the outage and the decision in the audit stream with a correlation ID.

Escalation: support lead owns the ERP relationship; security team owns browser
policy questions (D-011, D-012).
