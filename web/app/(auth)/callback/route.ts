import { NextRequest, NextResponse } from "next/server";

import { API_BASE, applySetCookies, forwardCookieHeader } from "@/lib/api";

/**
 * GET /callback — Authentik returns here with `?code=&state=`. We forward the query plus
 * the first-party flow cookie (`op_oauth`) to the FE1.1 backend `/auth/callback`, which
 * verifies the state, exchanges the code server-side (PKCE), upserts the user, and returns
 * the signed `op_session` cookie. We re-emit that cookie first-party and land the browser
 * on the dashboard. The code exchange and tokens stay entirely server-side (B-SEC-1).
 */
export async function GET(req: NextRequest): Promise<NextResponse> {
  const incoming = new URL(req.url);
  const query = incoming.searchParams.toString();
  const backend = await fetch(`${API_BASE}/auth/callback?${query}`, {
    headers: { cookie: forwardCookieHeader(req.headers.get("cookie")) },
    redirect: "manual",
    cache: "no-store",
  });
  // A bad/expired state fails the exchange backend-side (4xx, no session cookie) → send the
  // browser back to /login to restart rather than leaking the backend error body.
  if (backend.status >= 400) {
    return NextResponse.redirect(new URL("/login", incoming.origin), { status: 307 });
  }
  const resp = NextResponse.redirect(new URL("/dashboard", incoming.origin), {
    status: 307,
  });
  applySetCookies(backend, resp);
  return resp;
}
