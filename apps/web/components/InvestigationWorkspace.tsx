"use client";

import { useCallback, useEffect, useState } from "react";
import { apiGet, apiPost, ApiRequestError } from "@/lib/api";
import type { Investigation, InvestigationStep } from "@/lib/types";
import { useIdentity } from "./IdentityProvider";
import { TicketQueue } from "./TicketQueue";

interface AskResult {
  blocked: boolean;
  code: string;
  reason: string;
  answer: string | null;
  provider?: string;
  evidence_count?: number;
}

interface Approval {
  id: string;
  decision: string;
  risk_class: string;
  action_intent: string;
  approver: string | null;
  expires_at: string | null;
}

interface StepDraft {
  hypothesis: string;
  planned_action: string;
  risk_class: "read_only" | "modifying";
  status: "executed" | "failed" | "skipped";
  outcome: string;
  confirm_success: boolean;
}

const INITIAL: StepDraft = {
  hypothesis: "",
  planned_action: "",
  risk_class: "read_only",
  status: "executed",
  outcome: "",
  confirm_success: false,
};

export function InvestigationWorkspace({ id }: { id: string }) {
  const { user } = useIdentity();
  const [investigation, setInvestigation] = useState<Investigation | null>(null);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [draft, setDraft] = useState<StepDraft>(INITIAL);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [question, setQuestion] = useState("");
  const [askResult, setAskResult] = useState<AskResult | null>(null);
  const [askBusy, setAskBusy] = useState(false);

  const load = useCallback(() => {
    apiGet<Investigation>(`/api/v1/investigations/${id}`, user)
      .then(setInvestigation)
      .catch((cause: unknown) =>
        setError(
          cause instanceof ApiRequestError ? `${cause.code}: ${cause.message}` : "Could not load investigation.",
        ),
      );
    apiGet<Approval[]>(`/api/v1/investigations/${id}/approvals`, user)
      .then(setApprovals)
      .catch(() => setApprovals([]));
  }, [id, user]);

  useEffect(() => {
    setError(null);
    load();
  }, [load]);

  async function submitStep(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await apiPost(`/api/v1/investigations/${id}/steps`, user, draft);
      setDraft(INITIAL);
      load();
    } catch (cause: unknown) {
      setError(
        cause instanceof ApiRequestError ? `${cause.code}: ${cause.message}` : "Could not record the step.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function askAssistant(event: React.FormEvent) {
    event.preventDefault();
    if (!question.trim()) return;
    setAskBusy(true);
    setError(null);
    try {
      const result = await apiPost<AskResult>(
        `/api/v1/investigations/${id}/ask`,
        user,
        { question },
      );
      setAskResult(result);
      setQuestion("");
    } catch (cause: unknown) {
      setError(
        cause instanceof ApiRequestError ? `${cause.code}: ${cause.message}` : "Could not ask the assistant.",
      );
    } finally {
      setAskBusy(false);
    }
  }

  async function decide(approvalId: string, decision: "approved" | "denied") {
    setError(null);
    try {
      await apiPost(`/api/v1/actions/${approvalId}/approval`, user, { decision });
      load();
    } catch (cause: unknown) {
      setError(
        cause instanceof ApiRequestError ? `${cause.code}: ${cause.message}` : "Could not record the decision.",
      );
    }
  }

  return (
    <main id="main-content" className="hd-workspace">
      <TicketQueue />
      <section className="hd-canvas" aria-live="polite">
        {error ? (
          <div className="hd-error" role="alert">
            {error}
          </div>
        ) : null}
        {!investigation ? (
          <div aria-hidden="true">
            <div className="hd-skeleton hd-skeleton-line" style={{ width: 220, height: 30 }} />
            <div className="hd-panel">
              <div className="hd-skeleton hd-skeleton-line" />
              <div className="hd-skeleton hd-skeleton-line" />
              <div className="hd-skeleton hd-skeleton-line" />
            </div>
          </div>
        ) : null}
        {investigation ? (
          <>
            <p className="hd-eyebrow">Investigation {investigation.id}</p>
            <h1 className="hd-title">{investigation.symptoms}</h1>
            <div className="hd-ticket-meta">
              <span className="hd-chip" data-tone="verified">{investigation.state}</span>
              <span className="hd-chip">ticket {investigation.ticket_id}</span>
              <span className="hd-chip">{investigation.environment || "no environment recorded"}</span>
            </div>

            <article className="hd-panel" style={{ marginTop: 24 }}>
              <h2>Suggestions and evidence</h2>
              {investigation.suggestions.length === 0 ? (
                <div className="hd-empty">
                  No authorized record supports a suggestion. Describe the symptoms
                  in a step below and continue with read-only diagnostics.
                </div>
              ) : (
                investigation.suggestions.map((item) => (
                  <div className="hd-suggestion" key={item.id}>
                    <div className="hd-evidence-head">
                      <h3>{item.rank}. {item.label}</h3>
                      <span
                        className="hd-chip"
                        data-tone={item.origin === "historical_evidence" ? "verified" : undefined}
                        data-generated={item.origin === "generated_alternative"}
                      >
                        {item.origin === "historical_evidence" ? "historical evidence" : "generated alternative"}
                      </span>
                    </div>
                    <p className="hd-mono">confidence {item.confidence.toFixed(2)} · {item.rationale}</p>
                    {item.evidence.map((evidence, index) => (
                      <div className="hd-paper" key={`${item.id}-${index}`}>
                        {evidence.excerpt || "Evidence excerpt unavailable"}
                      </div>
                    ))}
                  </div>
                ))
              )}
            </article>

            <article className="hd-panel">
              <h2>Investigation steps</h2>
              {investigation.steps.length === 0 ? (
                <div className="hd-empty">No steps recorded yet.</div>
              ) : (
                <ol className="hd-timeline">
                  {investigation.steps.map((step: InvestigationStep) => (
                    <li className="hd-step" key={step.id}>
                      <span className="hd-step-marker" aria-hidden="true">{step.seq}</span>
                      <div>
                        <p className="hd-mono">
                          {step.risk_class} · {step.status}
                          {step.approval_required ? " · approval required" : ""}
                        </p>
                        <p>{step.planned_action}</p>
                        {step.outcome ? <div className="hd-paper">{step.outcome}</div> : null}
                        {step.error ? <p className="hd-mono" data-tone="danger">{step.error}</p> : null}
                      </div>
                    </li>
                  ))}
                </ol>
              )}
            </article>

            {approvals
              .filter(
                (item) =>
                  item.decision === "pending" &&
                  (!item.expires_at || new Date(item.expires_at) > new Date())
              )
              .map((item) => (
              <article className="hd-panel hd-approval" key={item.id}>
                <h2>Approval required</h2>
                <p>{item.action_intent}</p>
                <div className="hd-form-row">
                  <button type="button" className="hd-btn" onClick={() => decide(item.id, "approved")}>
                    Approve action
                  </button>
                  <button type="button" className="hd-btn" data-variant="quiet" onClick={() => decide(item.id, "denied")}>
                    Deny action
                  </button>
                </div>
              </article>
            ))}

            <article className="hd-panel">
              <h2>Ask about this ticket</h2>
              <p className="hd-subtitle">
                Only questions about this assigned ticket are answered. Requests
                for keys, credentials, other users&apos; data, or unrelated topics
                are blocked before any model is called.
              </p>
              <form onSubmit={askAssistant} className="hd-step-form">
                <input
                  aria-label="Question about this ticket"
                  name="ticket-question"
                  placeholder="Why did this step fail last time…"
                  autoComplete="off"
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                />
                <button type="submit" className="hd-btn" data-variant="quiet" disabled={askBusy || !question.trim()}>
                  {askBusy ? "Checking…" : "Ask"}
                </button>
              </form>
              {askResult ? (
                <div className="hd-paper" style={{ marginTop: 14 }} aria-live="polite" role="status">
                  {askResult.blocked ? (
                    <strong>
                      Blocked ({askResult.code}): {askResult.reason}
                    </strong>
                  ) : (
                    <span>
                      {askResult.answer} · {askResult.evidence_count ?? 0} authorized evidence cards
                    </span>
                  )}
                </div>
              ) : null}
            </article>

            <article className="hd-panel">
              <h2>Record a step</h2>
              <form onSubmit={submitStep} className="hd-step-form">
                <label>
                  Hypothesis
                  <input value={draft.hypothesis} onChange={(event) => setDraft({ ...draft, hypothesis: event.target.value })} />
                </label>
                <label>
                  Planned action
                  <input required minLength={3} value={draft.planned_action} onChange={(event) => setDraft({ ...draft, planned_action: event.target.value })} />
                </label>
                <label>
                  Risk
                  <select value={draft.risk_class} onChange={(event) => setDraft({ ...draft, risk_class: event.target.value as StepDraft["risk_class"] })}>
                    <option value="read_only">Read-only diagnostic</option>
                    <option value="modifying">Modifying action (needs approval)</option>
                  </select>
                </label>
                <label>
                  Result
                  <input value={draft.outcome} onChange={(event) => setDraft({ ...draft, outcome: event.target.value })} />
                </label>
                <label>
                  Status
                  <select value={draft.status} onChange={(event) => setDraft({ ...draft, status: event.target.value as StepDraft["status"] })}>
                    <option value="executed">Executed</option>
                    <option value="failed">Failed</option>
                    <option value="skipped">Skipped</option>
                  </select>
                </label>
                <label className="hd-checkbox">
                  <input type="checkbox" checked={draft.confirm_success} onChange={(event) => setDraft({ ...draft, confirm_success: event.target.checked })} />
                  Employee confirms successful resolution
                </label>
                <div className="hd-form-row">
                  <button type="submit" className="hd-btn" disabled={busy || draft.planned_action.trim().length < 3}>
                    {busy ? "Recording…" : "Record step"}
                  </button>
                  {investigation.state === "SuccessConfirmed" ? (
                    <a className="hd-btn" data-variant="quiet" href={`/closures/${investigation.id}`}>
                      Review closure draft
                    </a>
                  ) : null}
                </div>
              </form>
            </article>
          </>
        ) : null}
      </section>
    </main>
  );
}
