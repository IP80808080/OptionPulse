/**
 * Server-side session + tier resolver (BFF) — FE1.4.
 *
 * Tier (founder/paid/trial/anon) is ALWAYS derived server-side from the verified backend
 * session, never from a client-supplied value (B-CMP-3). The browser holds only the opaque
 * httpOnly `op_session` cookie; this module forwards it to the FE1.1 `/auth/me` endpoint,
 * which returns the DB-derived tier via the backend `TierGuard`.
 *
 * FAIL CLOSED: any missing cookie, non-200 response, network/parse error, or an
 * unrecognised tier value resolves to `anon` — never to an elevated tier. This mirrors the
 * backend `TierGuard` fail-closed contract so a malformed claim can never unlock paid data.
 *
 * `next/headers` is imported dynamically inside `getSession()` so the pure resolver below
 * (`normalizeTier`, `resolveSessionFromToken`) is unit-testable without a Next request
 * context.
 */
import { API_BASE, SESSION_COOKIE } from "./api";

export const TIERS = ["founder", "paid", "trial", "anon"] as const;
export type Tier = (typeof TIERS)[number];

export interface SessionInfo {
  authenticated: boolean;
  userId: string | null;
  tier: Tier;
}

/** The most-restrictive view. Every failure path returns this. */
export const ANON_SESSION: SessionInfo = {
  authenticated: false,
  userId: null,
  tier: "anon",
};

/**
 * Coerce a backend-supplied tier into a known tier, FAILING CLOSED. Only the three
 * server-issued tiers pass; anything else (unknown string, `anon`, empty, null, a number)
 * collapses to `anon`. Never returns an elevated tier for an unrecognised value (B-CMP-3).
 */
export function normalizeTier(raw: unknown): Tier {
  if (raw === "founder" || raw === "paid" || raw === "trial") return raw;
  return "anon";
}

/**
 * Resolve a session from a raw `op_session` token by asking the backend `/auth/me`.
 * Pure (no Next request context): `fetchImpl` and `apiBase` are injectable for tests.
 */
export async function resolveSessionFromToken(
  token: string | undefined,
  fetchImpl: typeof fetch = fetch,
  apiBase: string = API_BASE,
): Promise<SessionInfo> {
  if (!token) return ANON_SESSION;
  try {
    const res = await fetchImpl(`${apiBase}/auth/me`, {
      headers: { cookie: `${SESSION_COOKIE}=${token}` },
      cache: "no-store",
    });
    if (!res.ok) return ANON_SESSION;
    const data: unknown = await res.json();
    const record = (data ?? {}) as Record<string, unknown>;
    const tier = normalizeTier(record.tier);
    if (tier === "anon") return ANON_SESSION; // malformed/unknown claim → fail closed
    return {
      authenticated: true,
      userId: typeof record.user_id === "string" ? record.user_id : null,
      tier,
    };
  } catch {
    return ANON_SESSION; // network/parse error → fail closed (B-CMP-3)
  }
}

/**
 * Resolve the current request's session + tier. Call only from server code (Server
 * Components, route handlers). Reads the httpOnly cookie server-side; the token never
 * reaches the client (B-SEC-1).
 */
export async function getSession(): Promise<SessionInfo> {
  const { cookies } = await import("next/headers");
  const store = await cookies();
  return resolveSessionFromToken(store.get(SESSION_COOKIE)?.value);
}
