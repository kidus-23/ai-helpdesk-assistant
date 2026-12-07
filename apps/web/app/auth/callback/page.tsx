"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { handleCallback } from "@/lib/auth";

export default function AuthCallback() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    handleCallback()
      .then(() => router.replace("/tickets"))
      .catch((cause: unknown) => {
        setError(cause instanceof Error ? cause.message : "Sign-in failed.");
      });
  }, [router]);

  return (
    <main className="hd-workspace">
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
