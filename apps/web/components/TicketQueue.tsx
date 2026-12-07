"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { apiGet, ApiRequestError } from "@/lib/api";
import type { TicketSummary } from "@/lib/types";
import { FreshnessBadge } from "./FreshnessBadge";
import { useIdentity } from "./IdentityProvider";

export function TicketQueue() {
  const { user } = useIdentity();
  const [tickets, setTickets] = useState<TicketSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState("");
  const items = useRef<Array<HTMLAnchorElement | null>>([]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    apiGet<TicketSummary[]>("/api/v1/tickets", user)
      .then((data) => {
        if (active) setTickets(data);
      })
      .catch((cause: unknown) => {
        if (!active) return;
        setError(
          cause instanceof ApiRequestError
            ? `${cause.code}: ${cause.message}`
            : "Could not load tickets. Check that the API is running.",
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [user]);

  const visible = useMemo(() => {
    const needle = filter.trim().toLowerCase();
    if (!needle) return tickets;
    return tickets.filter((ticket) =>
      `${ticket.source_ticket_id} ${ticket.title} ${ticket.status} ${ticket.priority}`
        .toLowerCase()
        .includes(needle),
    );
  }, [tickets, filter]);

  function focusItem(index: number) {
    const target = items.current[index];
    if (target) target.focus();
  }

  function handleArrow(event: React.KeyboardEvent, index: number) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      focusItem(Math.min(index + 1, visible.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      if (index === 0) {
        document.getElementById("ticket-filter")?.focus();
      } else {
        focusItem(index - 1);
      }
    }
  }

  return (
    <aside
      id="ticket-queue"
      className="hd-rail"
      aria-label="Assigned tickets"
      aria-busy={loading}
    >
      <h2 className="hd-rail-title">Assigned tickets</h2>
      <p className="hd-rail-count">
        {loading ? "loading" : `${visible.length} in scope`}
      </p>
      <input
        id="ticket-filter"
        name="ticket-filter"
        className="hd-filter"
        placeholder="Filter by id, title, status…"
        autoComplete="off"
        spellCheck={false}
        value={filter}
        onChange={(event) => setFilter(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "ArrowDown" && visible.length > 0) {
            event.preventDefault();
            focusItem(0);
          }
        }}
      />
      {error ? (
        <p className="hd-error" role="alert">
          {error}
        </p>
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
      <ul className="hd-ticket-list">
        {visible.map((ticket, index) => (
          <li key={ticket.id}>
            <Link
              ref={(node) => {
                items.current[index] = node;
              }}
              className="hd-ticket-item"
              href={`/tickets/${ticket.id}`}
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
    </aside>
  );
}
