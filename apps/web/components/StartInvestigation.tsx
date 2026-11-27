"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { apiPost, ApiRequestError } from "@/lib/api";
import type { Investigation } from "@/lib/types";
import { useIdentity } from "./IdentityProvider";

export function StartInvestigation({
  ticketId,
  title,
}: {
  ticketId: string;
  title: string;
}) {
  const { user } = useIdentity();
  const router = useRouter();
  const [symptoms, setSymptoms] = useState(title);
  const [environment, setEnvironment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function start(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const investigation = await apiPost<Investigation>(
        "/api/v1/investigations",
        user,
        { ticket_id: Number(ticketId), symptoms, environment },
      );
      router.push(`/investigations/${investigation.id}`);
    } catch (cause: unknown) {
      setError(
        cause instanceof ApiRequestError
          ? `${cause.code}: ${cause.message}`
          : "Could not start an investigation.",
      );
      setBusy(false);
    }
  }

  return (
    <article className="hd-panel">
      <h2>Start an investigation</h2>
      <p className="hd-subtitle">
        The assistant searches your own history first, then authorized similar
        tickets. Every suggestion is labeled by origin and backed by evidence or
        explicitly marked as a generated alternative.
      </p>
      <form onSubmit={start} className="hd-step-form">
        <label>
          Symptoms to investigate
          <input required minLength={3} value={symptoms} onChange={(event) => setSymptoms(event.target.value)} />
        </label>
        <label>
          Environment (optional)
          <input value={environment} onChange={(event) => setEnvironment(event.target.value)} />
        </label>
        <button type="submit" className="hd-btn" disabled={busy || symptoms.trim().length < 3}>
          {busy ? "Starting…" : "Start investigation"}
        </button>
      </form>
      {error ? (
        <p className="hd-error" role="alert" style={{ marginTop: 12 }}>
          {error}
        </p>
      ) : null}
    </article>
  );
}
