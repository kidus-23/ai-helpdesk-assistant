"use client";

import Link from "next/link";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { apiGet, ApiRequestError } from "@/lib/api";
import type { TicketSummary } from "@/lib/types";
import { FreshnessBadge } from "./FreshnessBadge";
import { useIdentity } from "./IdentityProvider";

const PAGE_SIZE = 30;

export function TicketQueue({
  full = false,
  currentTicketId,
}: { full?: boolean; currentTicketId?: string } = {}) {
  const { user, authMode } = useIdentity();
  return <Queue key={`${authMode}:${user}`} user={user} full={full} currentTicketId={currentTicketId} />;
}

function Queue({
  user,
  full,
  currentTicketId,
}: { user: string; full: boolean; currentTicketId?: string }) {
  const [tickets, setTickets] = useState<TicketSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState("");
  const [view, setView] = useState("all");
  const [limit, setLimit] = useState(PAGE_SIZE);
  const [attempt, setAttempt] = useState(0);
  const filterId = useId();
  const filterInput = useRef<HTMLInputElement>(null);
  const items = useRef<Array<HTMLAnchorElement | null>>([]);
  const nextFocus = useRef<number | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    apiGet<TicketSummary[]>("/api/v1/tickets", user, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setTickets(data);
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return;
        setError(
          cause instanceof ApiRequestError
            ? `${cause.code}: ${cause.message}`
            : "Could not load tickets. Check that the API is running.",
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [user, attempt]);

  const visible = useMemo(() => {
    const needle = filter.trim().toLowerCase();
    return tickets.filter((ticket) => {
      const priority = ticket.priority.toLowerCase();
      if (view === "urgent" && priority !== "high" && priority !== "critical") return false;
      if (view === "review" && ticket.freshness_status === "fresh") return false;
      return !needle || `${ticket.source_ticket_id} ${ticket.title} ${ticket.status} ${priority}`
        .toLowerCase().includes(needle);
    });
  }, [tickets, filter, view]);
  const displayed = visible.slice(0, limit);
  const Region = full ? "section" : "aside";
  const count = visible.length === tickets.length
    ? `${tickets.length} in scope`
    : `${visible.length} of ${tickets.length} in scope`;

  function focusItem(index: number) {
    const target = items.current[index];
    if (target) target.focus();
  }

  function handleArrow(event: React.KeyboardEvent, index: number) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      focusItem(Math.min(index + 1, displayed.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      if (index === 0) {
        filterInput.current?.focus();
      } else {
        focusItem(index - 1);
      }
    }
  }

  return (
    <Region
      id="ticket-queue"
      className={full ? "hd-queue-board" : "hd-rail"}
      aria-label="Assigned tickets"
      aria-busy={loading}
    >
      {full ? null : <h2 className="hd-rail-title">Assigned tickets</h2>}
      <div className="hd-queue-controls">
        <div>
          <label htmlFor={filterId}>Filter tickets</label>
          <input
            ref={filterInput}
            id={filterId}
            name="ticket-filter"
            className="hd-filter"
            placeholder="Ticket ID, title, status, or priority"
            autoComplete="off"
            spellCheck={false}
            value={filter}
            onChange={(event) => {
              setFilter(event.target.value);
              setLimit(PAGE_SIZE);
            }}
            onKeyDown={(event) => {
              if (event.key === "ArrowDown" && items.current[0]) {
                event.preventDefault();
                focusItem(0);
              }
            }}
          />
        </div>
        {full ? (
          <div>
            <label htmlFor={`${filterId}-view`}>Triage view</label>
            <select
              className="hd-filter"
              id={`${filterId}-view`}
              value={view}
              onChange={(event) => {
                setView(event.target.value);
                setLimit(PAGE_SIZE);
              }}
            >
              <option value="all">All assignments</option>
              <option value="urgent">High and critical priority</option>
              <option value="review">Stale or unknown freshness</option>
            </select>
          </div>
        ) : null}
      </div>
      <p className="hd-rail-count" role="status">
        {loading ? "Loading tickets…" : error ? "Tickets unavailable" : count}
      </p>
      {error ? (
        <div className="hd-queue-state">
          <p className="hd-error" role="alert">{error}</p>
          <button className="hd-btn" onClick={() => setAttempt(attempt + 1)}>Retry</button>
        </div>
      ) : null}
      {loading ? (
        <div aria-hidden="true">
          {[0, 1, 2, 3].map((index) => (
            <div className="hd-ticket-skeleton" key={index}>
              <div className="hd-skeleton hd-skeleton-line" />
              <div className="hd-skeleton hd-skeleton-line" />
            </div>
          ))}
        </div>
      ) : null}
      {!loading && !error && visible.length === 0 ? (
        <div className="hd-queue-state">
          <p>{tickets.length === 0 ? "No tickets are assigned to you or your teams." : "No tickets match these filters."}</p>
          {tickets.length > 0 ? (
            <button
              className="hd-btn"
              data-variant="quiet"
              onClick={() => {
                setFilter("");
                setView("all");
                setLimit(PAGE_SIZE);
                filterInput.current?.focus();
              }}
            >
              Clear filters
            </button>
          ) : null}
        </div>
      ) : null}
      {!loading && !error && displayed.length > 0 ? (
        <ul className="hd-ticket-list">
          {displayed.map((ticket, index) => (
            <li key={ticket.id}>
              <Link
                ref={(node) => {
                  items.current[index] = node;
                  if (node && index === nextFocus.current) {
                    nextFocus.current = null;
                    node.focus();
                  }
                }}
                className="hd-ticket-item"
                href={`/tickets/${ticket.id}`}
                aria-current={currentTicketId === ticket.id ? "page" : undefined}
                prefetch={false}
                onKeyDown={(event) => handleArrow(event, index)}
              >
                <div className="hd-ticket-meta">
                  <span className="hd-id">{ticket.source_ticket_id}</span>
                  <span className="hd-chip" data-tone={ticket.priority.toLowerCase()}>
                    {ticket.priority}
                  </span>
                  <FreshnessBadge status={ticket.freshness_status} />
                </div>
                <p className="hd-ticket-item-title">{ticket.title}</p>
                <div className="hd-ticket-meta">
                  <span className="hd-chip">{ticket.status}</span>
                  <span className="hd-chip">{ticket.source_type}</span>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      ) : null}
      {displayed.length < visible.length ? (
        <button
          className="hd-btn hd-queue-more"
          data-variant="quiet"
          onClick={() => {
            nextFocus.current = displayed.length;
            setLimit(limit + PAGE_SIZE);
          }}
        >
          Show more tickets ({displayed.length} of {visible.length})
        </button>
      ) : null}
    </Region>
  );
}
