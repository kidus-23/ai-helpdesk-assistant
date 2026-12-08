# ADR 0008: Provider-neutral ERP profiles

Date: 2026-12-08. Status: accepted.

## Context

The first working ERP profile described MMCY Technology. A second organisation
would have different ticket identifiers, status words, date formats, column
names and DOM structure. Any of these left as constants in Python would turn a
configuration task into a code change and would encourage people to guess at
ERP behaviour.

## Decision

All organisation-specific values live in one JSON profile selected by
`ERP_PROFILE_PATH`:

- URLs, login instructions and the detail URL template.
- DOM selectors for rows, fields, links and events.
- `field_map`, which is applied when a row is converted into a `SourceTicket`.
- `ticket_id_pattern`, `status_values`, `priority_values` and `date_pattern`,
  which drive DOM discovery.
- `import_aliases`, which extend the legacy spreadsheet column map.
- Capability flags and the approval-gated posting selectors.

Directory role names stay outside the profile and are mapped with
`AUTH_ROLE_MAP`, `AUTH_ROLES_CLAIM` and `AUTH_TEAMS_CLAIM`, because they belong
to the identity provider rather than the ERP.

Two example profiles ship with the repository: one for MMCY and one synthetic
generic organisation. Both are unverified. `config/erp_profiles/README.md`
explains the review steps.

## Consequences

Moving to another ERP means editing a JSON file and verifying discovered
selectors against a live signed-in session. No connector code changes are
needed for differences covered by the profile. The remaining hard dependency is
the connector mode: `edge_cdp` and `edge_bridge` both assume an Edge session.
An organisation with an approved official API needs a new connector behind the
same port, not a change to the profile schema.
