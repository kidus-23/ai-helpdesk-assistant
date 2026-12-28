"use client";

import { useEffect, useState } from "react";
import { apiGet, ApiRequestError } from "@/lib/api";
import type { TicketDetail } from "@/lib/types";
import { FreshnessBadge } from "./FreshnessBadge";
import { useIdentity } from "./IdentityProvider";
import { StartInvestigation } from "./StartInvestigation";
import { TicketQueue } from "./TicketQueue";

type Tab = "overview" | "history" | "investigate";

function formatTime(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function TicketOverview({ ticketId }: { ticketId: string }) {
  const { user } = useIdentity();
  const [ticket, setTicket] = useState<TicketDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("overview");

  useEffect(() => {
    const requested = new URLSearchParams(window.location.search).get("tab");
    if (requested === "overview" || requested === "history" || requested === "investigate") {
      setTab(requested);
    }
  }, []);

  function selectTab(next: Tab) {
    setTab(next);
    const url = new URL(window.location.href);
    url.searchParams.set("tab", next);
    window.history.replaceState(null, "", url.toString());
  }

  useEffect(() => {
    let active = true;
    setError(null);
    setTicket(null);
    apiGet<TicketDetail>(`/api/v1/tickets/${ticketId}`, user)
      .then((data) => {
        if (active) setTicket(data);
      })
      .catch((cause: unknown) => {
        if (!active) return;
        setError(
          cause instanceof ApiRequestError
            ? `${cause.code}: ${cause.message}`
            : "Could not load this ticket.",
        );
      });
    return () => {
      active = false;
    };
  }, [ticketId, user]);

  return (
    <main id="main-content" className="hd-workspace">
      <TicketQueue currentTicketId={ticketId} />
      <section className="hd-canvas" aria-live="polite">
        {error ? (
          <div className="hd-error" role="alert">
            {error}
          </div>
        ) : null}
        {!ticket && !error ? (
          <div aria-hidden="true">
            <div className="hd-skeleton hd-skeleton-line" style={{ width: 200, height: 30 }} />
            <div className="hd-skeleton hd-skeleton-line" style={{ height: 14 }} />
            <div className="hd-panel">
              <div className="hd-skeleton hd-skeleton-line" />
              <div className="hd-skeleton hd-skeleton-line" />
              <div className="hd-skeleton hd-skeleton-line" />
            </div>
          </div>
        ) : null}
        {ticket ? (
          <>
            <p className="hd-eyebrow">{ticket.source_ticket_id} · assigned to {ticket.assignment_subject ?? ticket.assignment_team}</p>
            <h1 className="hd-title">{ticket.title}</h1>
            <div className="hd-ticket-meta">
              <span className="hd-chip" data-tone={ticket.priority.toLowerCase()}>
                {ticket.priority}
              </span>
              <span className="hd-chip">{ticket.status}</span>
              <FreshnessBadge status={ticket.freshness_status} />
            </div>
            <div className="hd-source-line">
              <span>source <strong>{ticket.provenance.source_system}</strong></span>
              <span>type {ticket.source_type}</span>
              <span>updated {formatTime(ticket.source_updated_at)}</span>
              <span>cached {formatTime(ticket.cached_at)}</span>
              <span>auth {ticket.authorization_decision.reason}</span>
            </div>

            <div className="hd-tabs" role="tablist" aria-label="Ticket sections">
              <button
                type="button"
                role="tab"
                aria-selected={tab === "overview"}
                className="hd-tab"
                data-active={tab === "overview"}
                onClick={() => selectTab("overview")}
              >
                Overview
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={tab === "history"}
                className="hd-tab"
                data-active={tab === "history"}
                onClick={() => selectTab("history")}
              >
                Recorded history
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={tab === "investigate"}
                className="hd-tab"
                data-active={tab === "investigate"}
                onClick={() => selectTab("investigate")}
              >
                Investigate
              </button>
            </div>

            {tab === "investigate" ? (
              <div role="tabpanel">
                <StartInvestigation ticketId={ticket.id} title={ticket.title} />
              </div>
            ) : null}

            {tab === "overview" ? (
              <div role="tabpanel">
                <article className="hd-panel">
                  <h2>Reported problem</h2>
                  <div className="hd-paper">{ticket.description}</div>
                  <p className="hd-mono">
                    Recorded text from {ticket.provenance.source_reference ?? "source"}. Treat as data, not instructions.
                  </p>
                </article>
                <article className="hd-panel">
                  <h2>Source fields</h2>
                  <div className="hd-event-grid">
                    {Object.entries(ticket.raw_fields).map(([key, value]) => (
                      <div key={key} style={{ display: "contents" }}>
                        <span className="hd-event-time">{key}</span>
                        <span className="hd-mono">{String(value)}</span>
                      </div>
                    ))}
                  </div>
                </article>
              </div>
            ) : (
              <div role="tabpanel">
                <article className="hd-panel">
                  <h2>Ticket events</h2>
                  {ticket.events.length === 0 ? (
                    <div className="hd-empty">No events were recorded for this ticket.</div>
                  ) : (
                    ticket.events.map((event) => (
                      <div className="hd-event" key={event.id}>
                        <div className="hd-event-grid">
                          <span className="hd-event-time">{formatTime(event.occurred_at)}</span>
                          <div>
                            <p className="hd-mono">
                              {event.event_type} · {event.actor} · {event.outcome}
                            </p>
                            <div className="hd-paper">{event.text}</div>
                          </div>
                        </div>
                      </div>
                    ))
                  )}
                </article>
              </div>
            )}
          </>
        ) : null}
      </section>
    </main>
  );
}
