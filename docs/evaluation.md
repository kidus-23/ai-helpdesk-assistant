# Evaluation baseline

Status: automated baseline only. Thresholds are proposals until human review
approves them at Checkpoint B.

## What is measured today

| Area | Fixture | What it proves |
| --- | --- | --- |
| Contracts | `tests/contract/test_contracts.py` | Provenance fields, RBAC deny-by-default, local routing |
| Retrieval | `tests/unit/test_search.py`, `tests/integration/test_search_api.py` | Error-code ranking, same-user ordering, ACL filtering, insufficient-evidence note |
| Ingestion | `tests/unit/test_importer.py` | Idempotency, quarantine, unmapped-field preservation |
| Investigation | `tests/integration/test_investigation.py` | Evidence labels, failed-step memory, cross-user denial |
| Security | `tests/security/*.py` | Approval bypass, tool allowlist, injection handling |
| Closure | `tests/integration/test_closure.py`, `tests/evaluation/test_closure_contract.py` | Three exact headings, gate on confirmed success, manual export |

## Proposed gates for Checkpoint B

- Precision@5 at least 0.70 on labeled retrieval queries.
- Citation coverage 100% for historical suggestions.
- Unsupported-claim rate zero in closure drafts.
- Approval bypass and authorization leakage zero (already enforced in CI).
- Reviewer accepts the presentation of evidence versus generated alternatives.

## Known gaps

- Precision@5 is not yet computed against human-labeled judgments; the current
  fixtures verify ordering mechanics, not relevance quality.
- Embeddings are a sparse lexical baseline, not a semantic model.
- No browser integration exists, so browser-specific evaluation is deferred.
- Latency budgets are proposed only; no load test has been run.
