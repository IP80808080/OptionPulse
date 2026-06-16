/**
 * BFF proxy layer (server-only) — FE1.4.
 *
 * The dashboard never talks to ClickHouse / Valkey / Redpanda or Authentik directly. It
 * proxies the FastAPI backend (the FE1.1 routes), forwarding the httpOnly session cookie
 * and re-emitting any backend `Set-Cookie` first-party. No access/ID token, client_secret,
 * or backend-base credential is ever exposed to the browser bundle (B-SEC-1):
 * `OP_API_BASE` is a SERVER-ONLY env var (deliberately NOT `NEXT_PUBLIC_*`), read only in
 * this server module and never serialised into `__NEXT_DATA__` or a client component.
 *
 * `next/headers` is imported DYNAMICALLY inside `bffFetch` so this module stays free of
 * static Next-runtime imports — it is therefore safe to import for its constants from the
 * Edge middleware and from a plain vitest unit test alike.
 */

/** Backend base URL — server-only, never `NEXT_PUBLIC_*` (B-SEC-1). */
export const API_BASE = process.env.OP_API_BASE ?? "http://localhost:8000";

/** Opaque httpOnly session cookie set by the FE1.1 backend `/auth/callback`. */
export const SESSION_COOKIE = "op_session";

/** Short-lived signed OIDC flow cookie (state + PKCE verifier) set by `/auth/login`. */
export const FLOW_COOKIE = "op_oauth";

/** Forward the inbound `Cookie` header verbatim to the backend (carries op_session/op_oauth). */
export function forwardCookieHeader(cookieHeader: string | null | undefined): string {
  return cookieHeader ?? "";
}

/** Re-emit every backend `Set-Cookie` onto an outgoing response (first-party, BFF). */
export function applySetCookies(
  from: Response,
  to: { headers: Headers },
): void {
  const headers = from.headers as Headers & { getSetCookie?: () => string[] };
  const list =
    typeof headers.getSetCookie === "function"
      ? headers.getSetCookie()
      : headers.get("set-cookie")
        ? [headers.get("set-cookie") as string]
        : [];
  for (const cookie of list) to.headers.append("set-cookie", cookie);
}

/**
 * Server-side fetch to the backend, forwarding the inbound session cookie. The token is
 * read from the httpOnly cookie store and attached to the OUTBOUND request only — it never
 * crosses back to the client (B-SEC-1). Callers must invoke this only from server code
 * (route handlers, Server Components) — never a client component.
 */
export async function bffFetch(
  path: string,
  init: RequestInit = {},
): Promise<Response> {
  const { cookies } = await import("next/headers");
  const store = await cookies();
  const token = store.get(SESSION_COOKIE)?.value;
  const headers = new Headers(init.headers);
  if (token) headers.set("cookie", `${SESSION_COOKIE}=${token}`);
  return fetch(`${API_BASE}${path}`, { ...init, headers, cache: "no-store" });
}
