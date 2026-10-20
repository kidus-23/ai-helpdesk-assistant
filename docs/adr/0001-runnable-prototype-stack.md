# ADR 0001: Runnable prototype stack

Date: 2026-10-20. Status: accepted for v0.1.0.

## Context

The project plan proposes Next.js, FastAPI, LangGraph, PostgreSQL/pgvector,
Redis, and Ollama. Those are proposals pending validation. The first milestone
must be demonstrable on a laptop without infrastructure or an ERP account.

## Decision

- Implement the API with FastAPI and the web app with Next.js/TypeScript.
- Use SQLite and SQLAlchemy for the local prototype; keep a PostgreSQL migration
  baseline for the proposed target.
- Implement retrieval as a local lexical baseline with a provider-shaped
  interface rather than installing an embedding service.
- Implement the investigation graph as a pure state-transition module with the
  same states as the planned LangGraph flow.
- Use a deterministic mock connector and a development identity header.

## Consequences

The slice runs with two commands and is testable in CI. None of these choices
are claimed to be the production architecture. Swapping the datastore, retrieval
backend, orchestrator, or identity provider is contained behind existing
interfaces, and each swap requires a new ADR plus discovery evidence.
