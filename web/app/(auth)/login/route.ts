import { NextRequest, NextResponse } from "next/server";

import { API_BASE, applySetCookies, forwardCookieHeader } from "@/lib/api";

/**
 * GET /login — start the Authentik OIDC flow via the FE1.1 backend `/auth/login`.
 *
 * We PROXY the backend (instead of redirecting the browser straight to it) so the
 * short-lived signed flow cookie (`op_oauth`, holding the CSRF state + PKCE verifier) is
 * set first-party to the dashboard origin (BFF). The browser only ever receives opaque
 * httpOnly cookies — no token, client_secret, or PKCE verifier is exposed (B-SEC-1).
 */
export async function GET(req: NextRequest): Promise<NextResponse> {
  const backend = await fetch(`${API_BASE}/auth/login`, {
    headers: { cookie: forwardCookieHeader(req.headers.get("cookie")) },
    redirect: "manual",
    cache: "no-store",
  });
  const location = backend.headers.get("location");
  if (!location) {
    return NextResponse.json({ error: "auth_unavailable" }, { status: 502 });
  }
  const resp = NextResponse.redirect(location, { status: 307 });
  applySetCookies(backend, resp);
  return resp;
}
