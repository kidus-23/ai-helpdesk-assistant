# Runbook: backup and recovery (prototype baseline)

The runnable prototype stores state in `data/helpdesk.db`. It is safe to copy
that file while the API is stopped; do not copy a live SQLite file mid-write.

## Backup

1. Stop the API process.
2. Copy `data/helpdesk.db` to the approved backup location with a timestamp.
3. Copy policy configuration, ADRs, and evaluation fixtures alongside it.
4. Never back up credentials, tokens, browser profiles, or raw model prompts.
   The development identity header is not a credential and is not persisted.

## Restore

1. Stop the API.
2. Replace `data/helpdesk.db` with the selected backup.
3. Start the API. `init_db()` sees an existing schema and leaves it intact.
4. Verify `GET /health`, then confirm a known ticket is visible to its granted
   subject and invisible to another employee.
5. Replay an interrupted import by re-uploading the original file. The file
   fingerprint makes already-completed imports a no-op; quarantined rows are
   preserved in `import_row_errors`.

## Proposed production target (not yet implemented)

PostgreSQL backups with PITR, migration-state capture, policy/evaluation
versioning, and a restore drill into an isolated environment. RPO/RTO are
unresolved discovery items (D-018) and must be approved before Phase 6.
