"use client";

import { useEffect, useRef, useState } from "react";
import { handleCallback } from "@/lib/auth";

export default function AuthCallback() {
  const started = useRef(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    handleCallback()
      .then(() => window.location.replace("/tickets"))
      .catch((cause: unknown) => {
        setError(cause instanceof Error ? cause.message : "Sign-in failed.");
      });
  }, []);

  return (
    <main id="main-content" className="hd-workspace">
      <section className="hd-canvas" style={{ gridColumn: "1 / -1" }}>
        <p className="hd-eyebrow">Microsoft 365</p>
        <h1 className="hd-title">Completing sign-in…</h1>
        {error ? (
          <div className="hd-error" role="alert">
            {error} Return to the app and try again.
          </div>
        ) : null}
      </section>
    </main>
  );
}
