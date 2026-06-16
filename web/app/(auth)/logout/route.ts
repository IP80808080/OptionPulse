import { NextRequest, NextResponse } from "next/server";

import {
  API_BASE,
  applySetCookies,
  forwardCookieHeader,
  SESSION_COOKIE,
} from "@/lib/api";

/**
 * POST /logout — clear the session. Proxies the FE1.1 backend `POST /auth/logout` (which
 * clears `op_session`), re-emits its cookie-clearing `Set-Cookie` first-party, and also
 * deletes the cookie locally as belt-and-suspenders, then redirects to the public home.
 * POST-only (mirrors the backend + avoids CSRF-via-link logout); call it from a form POST.
 */
export async function POST(req: NextRequest): Promise<NextResponse> {
  const origin = new URL(req.url).origin;
  const backend = await fetch(`${API_BASE}/auth/logout`, {
    method: "POST",
    headers: { cookie: forwardCookieHeader(req.headers.get("cookie")) },
    redirect: "manual",
    cache: "no-store",
  });
  const resp = NextResponse.redirect(new URL("/", origin), { status: 303 });
  applySetCookies(backend, resp);
  resp.cookies.delete(SESSION_COOKIE);
  return resp;
}
