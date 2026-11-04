"use client";

import { createContext, useContext, useEffect, useState } from "react";

export const DEMO_USERS = ["kidus", "maya", "admin"] as const;
export type DemoUser = (typeof DEMO_USERS)[number];

interface IdentityContextValue {
  user: string;
  setUser: (value: string) => void;
}

const IdentityContext = createContext<IdentityContextValue>({
  user: "kidus",
  setUser: () => undefined,
});

export function IdentityProvider({ children }: { children: React.ReactNode }) {
  const [user, setUserState] = useState<string>("kidus");

  useEffect(() => {
    try {
      const saved = window.localStorage?.getItem("hd-user");
      if (saved && DEMO_USERS.includes(saved as DemoUser)) {
        setUserState(saved);
      }
    } catch {
      // Storage may be unavailable in privacy modes; the default identity still works.
    }
  }, []);

  const setUser = (value: string) => {
    if (!DEMO_USERS.includes(value as DemoUser)) return;
    try {
      window.localStorage?.setItem("hd-user", value);
    } catch {
      // Keep the in-memory identity even when storage is blocked.
    }
    setUserState(value);
  };

  return (
    <IdentityContext.Provider value={{ user, setUser }}>
      {children}
    </IdentityContext.Provider>
  );
}

export function useIdentity(): IdentityContextValue {
  return useContext(IdentityContext);
}
