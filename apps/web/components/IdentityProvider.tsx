"use client";

import { createContext, useContext, useEffect, useState } from "react";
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
  setUser: (value: string) => void;
  signIn: () => void;
  signOut: () => void;
}

const IdentityContext = createContext<IdentityContextValue>({
  user: "kidus",
  displayName: "Kidus",
  authMode: "development",
  setUser: () => undefined,
  signIn: () => undefined,
  signOut: () => undefined,
});

export function IdentityProvider({ children }: { children: React.ReactNode }) {
  const [user, setUserState] = useState<string>("kidus");
  const [displayName, setDisplayName] = useState("Kidus");
  const [authMode, setAuthMode] = useState<"development" | "oidc">("development");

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
      value={{ user, displayName, authMode, setUser, signIn, signOut }}
    >
      {children}
    </IdentityContext.Provider>
  );
}

export function useIdentity(): IdentityContextValue {
  return useContext(IdentityContext);
}
