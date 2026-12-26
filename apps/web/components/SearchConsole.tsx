"use client";

import { useEffect, useState } from "react";
import { apiGet, apiPost, ApiRequestError } from "@/lib/api";
import type { EvidenceCard, SyncRun } from "@/lib/types";
import { useIdentity } from "./IdentityProvider";
import { TicketQueue } from "./TicketQueue";

interface SearchResponse {
  query: string;
  evidence: EvidenceCard[];
  sufficiency_note: string | null;
}

function formatTime(value: string | null): string {
  if (!value) return "unknown";
  return new Date(value).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function SearchConsole() {
  const { user } = useIdentity();
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<SearchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [syncError, setSyncError] = useState<string | null>(null);
  const [syncRuns, setSyncRuns] = useState<SyncRun[] | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    apiGet<SyncRun[]>("/api/v1/sync-runs", user, controller.signal)
      .then((runs) => {
        if (!controller.signal.aborted) setSyncRuns(runs);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setSyncError("Could not load cache status.");
          setSyncRuns([]);
        }
      });
    return () => controller.abort();
  }, [user]);

  async function refresh() {
    setSyncError(null);
    setRefreshing(true);
    try {
      const run = await apiPost<SyncRun>(
        "/api/v1/sync-runs",
        user,
        { mode: "on_demand" },
      );
      setSyncRuns((previous) => [run, ...(previous ?? [])]);
    } catch (cause: unknown) {
      setSyncError(
        cause instanceof ApiRequestError
          ? `${cause.code}: ${cause.message}${cause.retryGuidance ? ` ${cause.retryGuidance}` : ""}`
          : "Refresh failed.",
      );
    } finally {
      setRefreshing(false);
    }
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (query.trim().length < 2) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const data = await apiGet<SearchResponse>(
        `/api/v1/search?q=${encodeURIComponent(query.trim())}`,
        user,
      );
      setResult(data);
    } catch (cause: unknown) {
      setError(
        cause instanceof ApiRequestError
          ? `${cause.code}: ${cause.message}`
          : "Search is unavailable. Check that the API is running.",
      );
      setResult(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main id="main-content" className="hd-workspace">
      <TicketQueue />
      <section className="hd-canvas" aria-live="polite">
        <p className="hd-eyebrow">Local cache</p>
        <h1 className="hd-title">Search recorded resolutions</h1>
        <p className="hd-subtitle">
          Results are limited to your authorization scope. Your own historical
          tickets are ranked before organization-wide matches, and every card
          shows the features that produced its rank.
        </p>

        <article className="hd-panel">
          <h2>Cache status</h2>
          <p className="hd-mono">
              {syncRuns === null ? "Loading cache status…" : syncRuns.length
                ? `Last ${syncRuns[0].mode} run: ${syncRuns[0].status} · ${syncRuns[0].counts?.skipped ?? 0} records already current`
                : syncError ? "Cache status unavailable." : "No sync runs recorded yet."}
          </p>
          <div className="hd-form-row" style={{ marginTop: 10 }}>
            <button type="button" className="hd-btn" data-variant="quiet" onClick={refresh} disabled={refreshing || syncRuns === null}>
              {refreshing ? "Refreshing…" : "Refresh now"}
            </button>
            <span className="hd-mono">
              Stale records remain visible and labelled until a refresh completes.
            </span>
          </div>
          {syncError ? (
            <p className="hd-error" role="alert" style={{ marginTop: 12 }}>
              {syncError}
            </p>
          ) : null}
        </article>

        <form className="hd-form-row" onSubmit={submit}>
          <input
            className="hd-filter"
            style={{ maxWidth: 420, marginBottom: 0 }}
            aria-label="Search query"
            name="search-query"
            placeholder="Try VPN-4042 or shared mailbox…"
            autoComplete="off"
            spellCheck={false}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
          <button type="submit" className="hd-btn" disabled={busy || query.trim().length < 2}>
            {busy ? "Searching…" : "Search tickets"}
          </button>
        </form>

        {busy ? (
          <div aria-hidden="true" style={{ marginTop: 20 }}>
            {[0, 1, 2].map((index) => (
              <div className="hd-panel" key={index}>
                <div className="hd-skeleton hd-skeleton-line" />
                <div className="hd-skeleton hd-skeleton-line" />
              </div>
            ))}
          </div>
        ) : null}

        {error ? (
          <div className="hd-error" role="alert" style={{ marginTop: 18 }}>
            {error}
          </div>
        ) : null}

        {result ? (
          <div style={{ marginTop: 24 }}>
            <p className="hd-mono">
              {result.evidence.length} results for “{result.query}”
            </p>
            {result.sufficiency_note ? (
              <div className="hd-empty" style={{ margin: "12px 0 18px" }}>
                <p>{result.sufficiency_note}</p>
              </div>
            ) : null}
            {result.evidence.map((card) => (
              <article className="hd-evidence" key={`${card.entity_type}-${card.entity_id}`}>
                <div className="hd-evidence-head">
                  <h2 className="hd-evidence-title">{card.title}</h2>
                  <span className="hd-chip" data-tone="verified">
                    {card.confidence.toFixed(2)} confidence
                  </span>
                </div>
                <div className="hd-paper">{card.excerpt}</div>
                <p className="hd-mono">{card.rationale}</p>
                <div className="hd-feature-row">
                  {Object.entries(card.features).map(([name, value]) => (
                    <span className="hd-chip" key={name}>
                      {name.replace("_", " ")} {value.toFixed(2)}
                    </span>
                  ))}
                </div>
                <div className="hd-source-line">
                  <span>
                    source {card.provenance?.source_system ?? "unknown"} ·{" "}
                    {card.provenance?.source_ticket_id ?? card.entity_id}
                  </span>
                  <span>{card.success_count} verified successes</span>
                  <span>{card.failure_count} recorded failures</span>
                  <span>cached {formatTime(card.cached_at)}</span>
                </div>
                <a className="hd-btn" data-variant="quiet" href={`/tickets/${card.entity_id}`}>
                  Open ticket
                </a>
              </article>
            ))}
          </div>
        ) : null}
      </section>
    </main>
  );
}
