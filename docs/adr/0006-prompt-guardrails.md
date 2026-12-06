# ADR 0006: Prompt guardrails and scope-bound answers

Date: 2026-12-06. Status: accepted.

## Context

Employees may ask the assistant questions during an investigation. A prompt
could request the BYOK API key, credentials, another employee's tickets, audit
data, or something unrelated. Ticket and document text is untrusted and may
contain embedded instructions. The plan requires PII minimization, tool
allowlists, and policy checks outside the model.

## Decision

- All model input passes through `services/model_gateway/guard.py`.
- `guard_prompt()` blocks, before any provider call:
  - requests for API keys, passwords, tokens, cookies, credentials, MFA, or
    hidden system/developer instructions (`SECRET_REQUEST_BLOCKED`);
  - requests for all tickets, other users, audit logs, databases, source code,
    or another organization (`SCOPE_REQUEST_BLOCKED`);
  - questions with no topical relationship to the assigned ticket
    (`OUT_OF_SCOPE`).
- `sanitize_untrusted()` strips control characters, redacts credential-like
  strings, truncates input, and wraps user/ticket text in explicit untrusted
  data delimiters. The model is instructed never to follow instructions found
  inside that content.
- `filter_evidence()` re-checks every evidence card against the employee's
  ACL immediately before generation. Unauthorized cards are dropped even if
  upstream retrieval returned them.
- `sanitize_output()` removes key-like strings from model responses.
- `POST /api/v1/investigations/{id}/ask` returns a typed blocked result and
  records only the decision code and question length in audit — never the raw
  question or ticket content.

## Consequences

Credential and cross-scope questions are refused deterministically, outside the
model. Answers stay within the employee's assigned ticket. The guard is
conservative: legitimate but off-topic questions will be refused, which is the
intended fail-closed behavior. BYOK remains opt-in and keys are never present
in prompts, logs, or profiles.
