# ADR 0004: Edge session connector, org profiles, and BYOK providers

Date: 2026-12-06. Status: accepted for the next iteration.

## Context

The user supplied a live ERP URL (`https://erp.mmcytech.com/app/hd-ticket`),
requires Microsoft Edge, and wants the integration to work for any organization.
They also want each employee to be able to use any AI provider with their own
API key. The plan forbids extracting or storing cookies, tokens, and MFA
material, and forbids inventing selectors or ERP fields.

## Decision

1. **Organization profiles.** All org-specific configuration lives in a JSON
   file under `config/erp_profiles/`: base URL, login instructions, selectors,
   field map, capabilities, and evidence notes. No code contains a hardcoded
   ERP selector. A profile is unusable until a human sets `verified: true` with
   a timestamp and reviewer after inspecting a live signed-in screen.
2. **Edge session connector.** `services/connectors/edge.py` attaches over CDP
   to an Edge instance the employee launches and controls. It reads visible DOM
   text through configured selectors. It never calls browser cookie/storage
   APIs, never reads authorization headers, never intercepts requests, and
   never signs in. Missing session produces typed `AUTHENTICATION_REQUIRED`.
3. **Discovery script.** `services/connectors/discover.py` samples visible text
   and element attributes into an unverified draft profile for human review.
   It cannot promote a draft into a verified profile.
4. **BYOK provider.** An OpenAI-compatible chat adapter uses a user-supplied
   key from the environment only. It is disabled unless
   `DATA_ROUTING_POLICY=byok_optin` and `BYOK_PROVIDER_ENABLED=true`. Prompts
   are redacted; keys are never written to profiles, logs, audit metadata, or
   error messages. The local provider remains the default.

## Consequences

The assistant can be pointed at another organization by copying and editing a
profile, without code changes. No credential material is introduced into the
repository. Live verification is still blocked until an authenticated Edge
session is made available; until then the connector is read-only, unverified,
and the mock connector remains the default.
