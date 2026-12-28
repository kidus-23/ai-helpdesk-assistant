"use client";

import { useEffect, useRef, useState } from "react";
import { apiGet, ApiRequestError } from "@/lib/api";
import type { TicketDetail } from "@/lib/types";
import { FreshnessBadge } from "./FreshnessBadge";
import { useIdentity } from "./IdentityProvider";
import { StartInvestigation } from "./StartInvestigation";
import { TicketQueue } from "./TicketQueue";
import { TicketBrief } from "./TicketBrief";

const TABS = [
  { id: "overview", label: "Overview" },
  { id: "history", label: "Recorded history" },
  { id: "investigate", label: "Investigate" },
] as const;
type Tab = (typeof TABS)[number]["id"];

function formatTime(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function TicketOverview({ ticketId }: { ticketId: string }) {
  return <TicketContent key={ticketId} ticketId={ticketId} />;
}

function TicketContent({ ticketId }: { ticketId: string }) {
  const { user } = useIdentity();
  const [ticket, setTicket] = useState<TicketDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("overview");
  const tabButtons = useRef<Partial<Record<Tab, HTMLButtonElement | null>>>({});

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
    const controller = new AbortController();
    setError(null);
    setTicket(null);
    apiGet<TicketDetail>(`/api/v1/tickets/${ticketId}`, user, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setTicket(data);
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return;
        setError(
          cause instanceof ApiRequestError
            ? `${cause.code}: ${cause.message}`
            : "Could not load this ticket.",
        );
      });
    return () => controller.abort();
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
              {TABS.map(({ id, label }, index) => (
                <button
                  key={id}
                  id={`ticket-tab-${id}`}
                  ref={(node) => { tabButtons.current[id] = node; }}
                  type="button"
                  role="tab"
                  aria-controls={`ticket-panel-${id}`}
                  aria-selected={tab === id}
                  tabIndex={tab === id ? 0 : -1}
                  className="hd-tab"
                  data-active={tab === id}
                  onClick={() => selectTab(id)}
                  onKeyDown={(event) => {
                    const last = TABS.length - 1;
                    let next: number;
                    switch (event.key) {
                      case "ArrowRight": next = (index + 1) % TABS.length; break;
                      case "ArrowLeft": next = (index + last) % TABS.length; break;
                      case "Home": next = 0; break;
                      case "End": next = last; break;
                      default: return;
                    }
                    event.preventDefault();
                    selectTab(TABS[next].id);
                    tabButtons.current[TABS[next].id]?.focus();
                  }}
                >
                  {label}
                </button>
              ))}
            </div>

            <div id="ticket-panel-investigate" role="tabpanel" aria-labelledby="ticket-tab-investigate" hidden={tab !== "investigate"}>
              {tab === "investigate" ? <StartInvestigation ticketId={ticket.id} title={ticket.title} /> : null}
            </div>

            <div id="ticket-panel-overview" role="tabpanel" aria-labelledby="ticket-tab-overview" hidden={tab !== "overview"}>
                <TicketBrief ticket={ticket} openHistory={() => {
                  selectTab("history");
                  tabButtons.current.history?.focus();
                }} />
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
            <div id="ticket-panel-history" role="tabpanel" aria-labelledby="ticket-tab-history" hidden={tab !== "history"} tabIndex={0}>
              {tab === "history" ? (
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
              ) : null}
            </div>
          </>
        ) : null}
      </section>
    </main>
  );
}
