"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { apiGet, ApiRequestError } from "@/lib/api";
import type { Investigation } from "@/lib/types";
import { useIdentity } from "./IdentityProvider";

export function InvestigationList() {
  const { user } = useIdentity();
  const [items, setItems] = useState<Investigation[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiGet<Investigation[]>("/api/v1/investigations", user)
      .then(setItems)
      .catch((cause: unknown) =>
        setError(
          cause instanceof ApiRequestError ? `${cause.code}: ${cause.message}` : "Could not load investigations.",
        ),
      );
  }, [user]);

  return (
    <main id="main-content" className="hd-workspace">
      <section className="hd-canvas" style={{ gridColumn: "1 / -1" }}>
        <p className="hd-eyebrow">Your work</p>
        <h1 className="hd-title">Investigations</h1>
        {error ? (
          <div className="hd-error" role="alert">{error}</div>
        ) : null}
        {items.length === 0 && !error ? (
          <div className="hd-empty">
            <p>No investigations yet. Open a ticket and use the Investigate tab.</p>
            <Link className="hd-btn" data-variant="quiet" href="/tickets">Go to tickets</Link>
          </div>
        ) : null}
        {items.map((item) => (
          <article className="hd-panel" key={item.id}>
            <div className="hd-evidence-head">
              <h2>
                <Link href={`/investigations/${item.id}`}>{item.symptoms}</Link>
              </h2>
              <span className="hd-chip" data-tone="verified">{item.state}</span>
            </div>
            <p className="hd-mono">
              {item.id} · ticket {item.ticket_id} · {item.steps.length} steps ·{" "}
              {item.suggestions.length} suggestions
            </p>
          </article>
        ))}
      </section>
    </main>
  );
}
