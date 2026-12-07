"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { isAuthConfigured } from "@/lib/auth";
import { DEMO_USERS, useIdentity } from "./IdentityProvider";

const LINKS = [
  { href: "/tickets", label: "Tickets" },
  { href: "/investigations", label: "Investigations" },
  { href: "/search", label: "Search" },
  { href: "/imports", label: "Imports" },
];

export function AppHeader() {
  const pathname = usePathname();
  const { user, displayName, authMode, setUser, signIn, signOut } = useIdentity();

  return (
    <header className="hd-header">
      <div className="hd-mark">
        <span className="hd-mark-glyph" aria-hidden="true" />
        <span>Helpdesk Assistant</span>
      </div>
      <nav className="hd-nav" aria-label="Primary">
        {LINKS.map((link) => (
          <Link
            key={link.href}
            href={link.href}
            data-active={pathname.startsWith(link.href)}
            aria-current={pathname.startsWith(link.href) ? "page" : undefined}
          >
            {link.label}
          </Link>
        ))}
      </nav>
      <div className="hd-header-right">
        <span className="hd-mono hd-version">v0.1.0 · local_sensitive</span>
        {isAuthConfigured() ? (
          <div className="hd-identity">
            {authMode === "oidc" ? (
              <>
                <span className="hd-mono" title={user}>{displayName}</span>
                <button type="button" className="hd-btn" data-variant="quiet" onClick={signOut}>
                  Sign out
                </button>
              </>
            ) : (
              <button type="button" className="hd-btn" onClick={signIn}>
                Sign in with Microsoft
              </button>
            )}
          </div>
        ) : (
          <div className="hd-identity">
            <label htmlFor="identity-select">Acting as</label>
            <select
              id="identity-select"
              value={user}
              onChange={(event) => setUser(event.target.value)}
            >
              {DEMO_USERS.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>
    </header>
  );
}
