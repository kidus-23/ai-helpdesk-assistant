"use client";

/** Microsoft 365 public-client sign-in with PKCE. No client secret in the browser. */

const TENANT = process.env.NEXT_PUBLIC_AUTHORITY_TENANT || "common";
const CLIENT_ID = process.env.NEXT_PUBLIC_AUTH_CLIENT_ID || "";
const AUTHORITY = `https://login.microsoftonline.com/${TENANT}/oauth2/v2.0`;
const REDIRECT_PATH = "/auth/callback";
const VERIFIER_KEY = "hd-pkce-verifier";
const STATE_KEY = "hd-pkce-state";
const NONCE_KEY = "hd-pkce-nonce";
const TOKEN_KEY = "hd-id-token";

function base64url(input: Uint8Array): string {
  let binary = "";
  for (const byte of input) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function randomBytes(length: number): Uint8Array {
  return crypto.getRandomValues(new Uint8Array(length));
}

async function challenge(verifier: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
  return base64url(new Uint8Array(digest));
}

export function isAuthConfigured(): boolean {
  return CLIENT_ID.length > 0;
}

export function redirectUri(): string {
  return `${window.location.origin}${REDIRECT_PATH}`;
}

export async function signIn(): Promise<void> {
  if (!isAuthConfigured()) return;
  const verifier = base64url(randomBytes(32));
  const state = base64url(randomBytes(16));
  const nonce = base64url(randomBytes(16));
  sessionStorage.setItem(VERIFIER_KEY, verifier);
  sessionStorage.setItem(STATE_KEY, state);
  sessionStorage.setItem(NONCE_KEY, nonce);

  const params = new URLSearchParams({
    client_id: CLIENT_ID,
    response_type: "code",
    redirect_uri: redirectUri(),
    response_mode: "query",
    scope: "openid profile email",
    state,
    nonce,
    code_challenge: await challenge(verifier),
    code_challenge_method: "S256",
  });
  window.location.assign(`${AUTHORITY}/authorize?${params.toString()}`);
}

export async function handleCallback(): Promise<void> {
  const params = new URLSearchParams(window.location.search);
  const code = params.get("code");
  const state = params.get("state");
  const expectedState = sessionStorage.getItem(STATE_KEY);
  const verifier = sessionStorage.getItem(VERIFIER_KEY);
  if (!code || !state || !verifier || state !== expectedState) {
    throw new Error("Sign-in state did not match. Start sign-in again.");
  }

  const response = await fetch(`${AUTHORITY}/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      client_id: CLIENT_ID,
      grant_type: "authorization_code",
      code,
      redirect_uri: redirectUri(),
      code_verifier: verifier,
    }).toString(),
  });
  if (!response.ok) throw new Error("Microsoft sign-in failed. Try again.");

  const body = (await response.json()) as { id_token?: string; error?: string };
  if (!body.id_token || body.error) throw new Error("No identity token was returned.");
  sessionStorage.setItem(TOKEN_KEY, body.id_token);
  sessionStorage.removeItem(VERIFIER_KEY);
  sessionStorage.removeItem(STATE_KEY);
  sessionStorage.removeItem(NONCE_KEY);
}

export function getIdToken(): string | null {
  if (typeof window === "undefined") return null;
  return sessionStorage.getItem(TOKEN_KEY);
}

export function getDisplayClaims(): { name: string; subject: string } | null {
  const token = getIdToken();
  if (!token) return null;
  try {
    const payload = token.split(".")[1];
    const claims = JSON.parse(atob(payload.replace(/-/g, "+").replace(/_/g, "/")));
    return {
      name: String(claims.name || claims.preferred_username || "Signed in"),
      subject: String(claims.oid || claims.sub || ""),
    };
  } catch {
    return { name: "Signed in", subject: "" };
  }
}

export function signOut(): void {
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(VERIFIER_KEY);
  sessionStorage.removeItem(STATE_KEY);
  sessionStorage.removeItem(NONCE_KEY);
}
