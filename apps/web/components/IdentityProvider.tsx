"use client";

import { createContext, Fragment, useContext, useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import {
  getDisplayClaims,
  getIdToken,
  isAuthConfigured,
  signIn as startSignIn,
  signOut as clearSession,
} from "@/lib/auth";

export const DEMO_USERS = ["kidus", "maya", "admin"] as const;
export type DemoUser = (typeof DEMO_USERS)[number];

interface IdentityContextValue {
  user: string;
  displayName: string;
  authMode: "development" | "oidc";
  ready: boolean;
  setUser: (value: string) => void;
  signIn: () => void;
  signOut: () => void;
}

const IdentityContext = createContext<IdentityContextValue>({
  user: "kidus",
  displayName: "Kidus",
  authMode: "development",
  ready: false,
  setUser: () => undefined,
  signIn: () => undefined,
  signOut: () => undefined,
});

export function IdentityProvider({ children }: { children: React.ReactNode }) {
  const [user, setUserState] = useState<string>("kidus");
  const [displayName, setDisplayName] = useState("Kidus");
  const [authMode, setAuthMode] = useState<"development" | "oidc">("development");
  const [ready, setReady] = useState(false);

  useEffect(() => {
    try {
      if (isAuthConfigured() && getIdToken()) {
        const claims = getDisplayClaims();
        setUserState(claims?.subject || "m365-user");
        setDisplayName(claims?.name || "Signed in");
        setAuthMode("oidc");
        return;
      }
      const saved = window.localStorage?.getItem("hd-user");
      if (saved && DEMO_USERS.includes(saved as DemoUser)) {
        setUserState(saved);
        setDisplayName(saved === "admin" ? "Support Lead" : saved);
      }
    } catch {
      // Storage may be unavailable; the default identity still works.
    } finally {
      setReady(true);
    }
  }, []);

  const setUser = (value: string) => {
    if (authMode === "oidc" || !DEMO_USERS.includes(value as DemoUser)) return;
    try {
      window.localStorage?.setItem("hd-user", value);
    } catch {
      // Keep the in-memory identity even when storage is blocked.
    }
    setUserState(value);
    setDisplayName(value === "admin" ? "Support Lead" : value);
  };

  const signIn = () => {
    void startSignIn();
  };

  const signOut = () => {
    clearSession();
    setAuthMode("development");
    setUserState("kidus");
    setDisplayName("Kidus");
  };

  return (
    <IdentityContext.Provider
      value={{ user, displayName, authMode, ready, setUser, signIn, signOut }}
    >
      {children}
    </IdentityContext.Provider>
  );
}

export function IdentityContent({ children }: { children: React.ReactNode }) {
  const { user, authMode, ready, signIn } = useIdentity();
  const pathname = usePathname();
  if (!ready) {
    return <main id="main-content" className="hd-canvas" role="status">Loading workspace…</main>;
  }
  if (isAuthConfigured() && authMode !== "oidc" && pathname !== "/auth/callback") {
    return (
      <main id="main-content" className="hd-canvas">
        <h1 className="hd-title">Sign in to your workspace</h1>
        <p className="hd-subtitle">Use your Microsoft account to see your assigned tickets and investigations.</p>
        <button className="hd-btn" onClick={signIn}>Sign in with Microsoft</button>
      </main>
    );
  }

  // Reset all page-local records, drafts, and pending results when identity changes.
  return <Fragment key={`${authMode}:${user}`}>{children}</Fragment>;
}

export function useIdentity(): IdentityContextValue {
  return useContext(IdentityContext);
}
