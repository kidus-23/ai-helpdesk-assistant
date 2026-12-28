"use client";

import { useState } from "react";
import type { TicketDetail } from "@/lib/types";

const dateTime = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
});

export function TicketBrief({
  ticket,
  openHistory,
}: {
  ticket: TicketDetail;
  openHistory: () => void;
}) {
  const latest = ticket.events[ticket.events.length - 1];
  const [draft, setDraft] = useState("");
  const [feedback, setFeedback] = useState("");

  function makeDraft(kind: "update" | "details") {
    const opening = `Hi,\n\nI'm following up on ticket ${ticket.source_ticket_id}.`;
    setDraft(kind === "update"
      ? `${opening} I'm reviewing the issue and will share an update when I have more information.\n\nThanks`
      : `${opening} Could you share when this last happened, what you were trying to do, and any error message you saw? Please leave out passwords or other sensitive information.\n\nThanks`);
    setFeedback("");
  }

  async function copyDraft() {
    try {
      await navigator.clipboard.writeText(draft);
      setFeedback("Draft copied.");
    } catch {
      setFeedback("Clipboard unavailable. Select the draft and copy it manually.");
    }
  }

  return (
    <article className="hd-panel hd-ticket-brief">
      <h2>Ticket brief</h2>
      {latest ? (
        <>
          <p className="hd-mono">
            Latest recorded activity · <time dateTime={latest.occurred_at}>{dateTime.format(new Date(latest.occurred_at))}</time>
            {" · "}{latest.event_type.replaceAll("_", " ")} · {latest.outcome}
          </p>
          {latest.text.trim() ? <p className="hd-paper hd-brief-excerpt">{latest.text}</p> : null}
          <button type="button" className="hd-btn" data-variant="quiet" onClick={openHistory}>
            View recorded history ({ticket.events.length})
          </button>
        </>
      ) : (
        <p className="hd-subtitle">No activity has been recorded yet.</p>
      )}

      <details className="hd-reply-draft">
        <summary>Draft a requester update</summary>
        <p className="hd-subtitle">Start from a template, edit it, then copy it to your ticketing app.</p>
        <div className="hd-form-row">
          <button type="button" className="hd-btn" data-variant="quiet" onClick={() => makeDraft("update")} disabled={Boolean(draft.trim())}>
            Acknowledge ticket
          </button>
          <button type="button" className="hd-btn" data-variant="quiet" onClick={() => makeDraft("details")} disabled={Boolean(draft.trim())}>
            Request more details
          </button>
        </div>
        <label className="hd-step-form">
          Requester update draft
          <textarea rows={6} className="hd-filter" value={draft} onChange={(event) => {
            setDraft(event.target.value);
            setFeedback("");
          }} />
        </label>
        <div className="hd-form-row">
          <button type="button" className="hd-btn" onClick={copyDraft} disabled={!draft.trim()}>
            Copy draft
          </button>
          <button type="button" className="hd-btn" data-variant="quiet" disabled={!draft.trim()} onClick={() => {
            setDraft("");
            setFeedback("");
          }}>
            Clear draft
          </button>
        </div>
        <p role="status" className="hd-mono">{feedback}</p>
      </details>
    </article>
  );
}
