"use client";

import { useEffect, useState } from "react";
import { apiGet, apiUpload, ApiRequestError } from "@/lib/api";
import type { ImportReport } from "@/lib/types";
import { useIdentity } from "./IdentityProvider";
import { TicketQueue } from "./TicketQueue";

interface ImportRun {
  id: string;
  filename: string;
  fingerprint: string;
  status: string;
  counts: Record<string, number>;
  actor: string;
  created_at: string;
}

interface ErpStatus {
  connector: string;
  state: string;
  detail: string;
  organization?: string;
  profile_verified?: boolean;
  instructions?: string;
}

interface ImportDetail {
  errors: string[];
  quarantined_rows: Array<{
    row_number: number;
    errors: string[];
    raw_fields: Record<string, unknown>;
  }>;
}

function formatTime(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function ImportConsole() {
  const { user } = useIdentity();
  const [runs, setRuns] = useState<ImportRun[]>([]);
  const [erp, setErp] = useState<ErpStatus | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<ImportReport | null>(null);
  const [detail, setDetail] = useState<ImportDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const canImport = user !== "kidus";

  const loadRuns = () => {
    apiGet<ImportRun[]>("/api/v1/imports", user)
      .then(setRuns)
      .catch((cause: unknown) => {
        setError(
          cause instanceof ApiRequestError
            ? `${cause.code}: ${cause.message}`
            : "Could not load import runs.",
        );
      });
  };

  useEffect(() => {
    setError(null);
    if (canImport) {
      loadRuns();
      apiGet<ErpStatus>("/api/v1/erp/status", user)
        .then(setErp)
        .catch(() => setErp(null));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, canImport]);

  async function upload() {
    if (!file) return;
    setBusy(true);
    setError(null);
    setReport(null);
    setDetail(null);
    try {
      const result = await apiUpload<ImportReport>("/api/v1/imports", user, file);
      setReport(result);
      const full = await apiGet<ImportDetail>(
        `/api/v1/imports/${result.run_id}`,
        user,
      );
      setDetail(full);
      loadRuns();
    } catch (cause: unknown) {
      setError(
        cause instanceof ApiRequestError
          ? `${cause.code}: ${cause.message}`
          : "Upload failed. Check the file and try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <main id="main-content" className="hd-workspace">
      <TicketQueue />
      <section className="hd-canvas" aria-live="polite">
        <p className="hd-eyebrow">Administration</p>
        <h1 className="hd-title">Legacy ticket imports</h1>
        <p className="hd-subtitle">
          Upload an Excel or CSV export from the former workflow. Rows are
          normalized, checked against known assignments, and quarantined when
          scope cannot be verified. Re-uploading the same file is a no-op.
        </p>

        {!canImport ? (
          <div className="hd-empty">
            <p>
              Your role cannot import files. Switch to <strong>admin</strong> in
              the header to use this console.
            </p>
          </div>
        ) : (
          <article className="hd-panel">
            <h2>Upload an export</h2>
            <div className="hd-form-row">
              <input
                type="file"
                accept=".csv,.tsv,.xlsx,.xls"
                aria-label="Legacy export file"
                onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              />
              <button
                type="button"
                className="hd-btn"
                disabled={!file || busy}
                onClick={upload}
              >
                {busy ? "Importing…" : "Import file"}
              </button>
            </div>
          </article>
        )}

        {erp ? (
          <article className="hd-panel">
            <h2>Live ERP connection</h2>
            <p className="hd-mono">
              {erp.connector} · {erp.state} · {erp.organization ?? "no profile"}
            </p>
            {erp.state === "authentication_required" ? (
              <div className="hd-paper">{erp.instructions}</div>
            ) : (
              <p>{erp.detail}</p>
            )}
          </article>
        ) : null}

        {error ? (
          <div className="hd-error" role="alert">
            {error}
          </div>
        ) : null}

        {report ? (
          <article className="hd-panel">
            <h2>Import report</h2>
            <p className="hd-mono">
              {report.filename} · {report.parser_version} · {report.run_id}
            </p>
            <div className="hd-report-grid">
              {[
                ["Rows seen", report.rows_seen],
                ["Imported", report.rows_imported],
                ["Updated", report.rows_updated],
                ["Skipped", report.rows_skipped],
                ["Quarantined", report.rows_quarantined],
              ].map(([label, value]) => (
                <div className="hd-report-item" key={String(label)}>
                  <span className="hd-mono">{label}</span>
                  <strong>{value}</strong>
                </div>
              ))}
            </div>
            {detail?.quarantined_rows.length ? (
              <div>
                <h2>Quarantined rows</h2>
                {detail.quarantined_rows.map((row) => (
                  <div className="hd-paper" key={row.row_number}>
                    Row {row.row_number}: {row.errors.join(" ")}
                  </div>
                ))}
              </div>
            ) : null}
          </article>
        ) : null}

        {canImport ? (
          <article className="hd-panel">
            <h2>Previous runs</h2>
            {runs.length === 0 ? (
              <div className="hd-empty">
                <p>No imports yet. Upload an export above to begin.</p>
              </div>
            ) : (
              runs.map((run) => (
                <div className="hd-event" key={run.id}>
                  <div className="hd-event-grid">
                    <span className="hd-event-time">{formatTime(run.created_at)}</span>
                    <div>
                      <p className="hd-mono">
                        {run.filename} · {run.status} · {run.actor}
                      </p>
                      <p>
                        {run.counts?.rows_imported ?? 0} imported,{" "}
                        {run.counts?.rows_quarantined ?? 0} quarantined
                      </p>
                    </div>
                  </div>
                </div>
              ))
            )}
          </article>
        ) : null}
      </section>
    </main>
  );
}
