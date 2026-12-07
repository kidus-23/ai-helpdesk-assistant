"use client";

import { useEffect, useState } from "react";
import { apiGet, apiPatch, apiPost, ApiRequestError, API_BASE } from "@/lib/api";
import type { ClosureDraft } from "@/lib/types";
import { useIdentity } from "./IdentityProvider";

const SECTIONS = [
  ["issue_identification_method", "Issue Identification Method"],
  ["problem_description", "Problem Description"],
  ["solution_provided", "Solution Provided"],
] as const;

export function ClosureReview({ id }: { id: string }) {
  const { user } = useIdentity();
  const [draft, setDraft] = useState<ClosureDraft | null>(null);
  const [fields, setFields] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    apiGet<ClosureDraft>(`/api/v1/closures/${id}`, user)
      .then((data) => {
        setDraft(data);
        setFields({
          issue_identification_method: data.issue_identification_method,
          problem_description: data.problem_description,
          solution_provided: data.solution_provided,
        });
      })
      .catch((cause: unknown) =>
        setError(
          cause instanceof ApiRequestError ? `${cause.code}: ${cause.message}` : "Could not load closure draft.",
        ),
      );
  }, [id, user]);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      const updated = await apiPatch<ClosureDraft>(`/api/v1/closures/${id}`, user, fields);
      setDraft(updated);
    } catch (cause: unknown) {
      setError(
        cause instanceof ApiRequestError ? `${cause.code}: ${cause.message}` : "Could not save edits.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function copyClosure() {
    if (!draft) return;
    const text = [
      "Issue Identification Method",
      draft.issue_identification_method,
      "",
      "Problem Description",
      draft.problem_description,
      "",
      "Solution Provided",
      draft.solution_provided,
      "",
    ].join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1200);
    } catch {
      setError("Clipboard is unavailable. Use the manual-entry export instead.");
    }
  }

  async function approve() {
    setBusy(true);
    setError(null);
    try {
      const approved = await apiPost<ClosureDraft>(
        `/api/v1/closures/${id}/approve`,
        user,
        {},
      );
      setDraft(approved);
    } catch (cause: unknown) {
      setError(
        cause instanceof ApiRequestError ? `${cause.code}: ${cause.message}` : "Could not approve closure.",
      );
    } finally {
      setBusy(false);
    }
  }

  const locked = draft?.review_state !== "draft";

  return (
    <main id="main-content" className="hd-workspace">
      <section className="hd-canvas" style={{ gridColumn: "1 / -1" }}>
        <p className="hd-eyebrow">Closure review</p>
        <h1 className="hd-title">Review and approve closure</h1>
        <p className="hd-subtitle">
          Generation is allowed only after successful resolution is confirmed.
          The draft contains exactly three sections; edit factual text before
          approving. The mock connector cannot mutate the ERP, so approval
          produces a manual-entry export.
        </p>
        {error ? (
          <div className="hd-error" role="alert">{error}</div>
        ) : null}
        {!draft ? <p className="hd-loading">Loading draft…</p> : null}
        {draft ? (
          <>
            <div className="hd-ticket-meta">
              <span className="hd-chip" data-tone="verified">{draft.review_state}</span>
              <span className="hd-chip">{draft.evidence_refs.length} evidence references</span>
              <span className="hd-chip">
                {(draft.factuality?.unsupported_claims ?? []).length} unsupported claims
              </span>
            </div>
            <article className="hd-panel" style={{ marginTop: 22 }}>
              {SECTIONS.map(([field, label]) => (
                <label className="hd-closure-field" key={field}>
                  <span>{label}</span>
                  <textarea
                    rows={5}
                    disabled={locked}
                    value={fields[field] ?? ""}
                    onChange={(event) => setFields({ ...fields, [field]: event.target.value })}
                  />
                </label>
              ))}
              <div className="hd-form-row">
                <button type="button" className="hd-btn" data-variant="quiet" disabled={busy || locked} onClick={save}>
                  Save edits
                </button>
                <button type="button" className="hd-btn" disabled={busy || locked} onClick={approve}>
                  Approve closure
                </button>
                <button type="button" className="hd-btn" data-variant="quiet" onClick={copyClosure} aria-live="polite">
                  {copied ? "Copied" : "Copy closure"}
                </button>
                <a
                  className="hd-btn"
                  data-variant="quiet"
                  href={`${API_BASE}/api/v1/closures/${id}/export`}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Open manual-entry export
                </a>
              </div>
              {draft.submission_result ? (
                <p className="hd-mono" style={{ marginTop: 12 }}>
                  Submission: {draft.submission_result} · no ERP mutation occurred
                </p>
              ) : null}
            </article>
          </>
        ) : null}
      </section>
    </main>
  );
}
