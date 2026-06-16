import { NextRequest, NextResponse } from "next/server";

/**
 * Route guard (Edge) — FE1.4.
 *
 * Redirects unauthenticated access to gated routes (`/dashboard/*`) to `/login`. This is a
 * convenience gate only: it presence-checks the httpOnly session cookie. It is NOT the tier
 * authority — every gated page RE-DERIVES tier server-side via `getSession()` and fails
 * closed (B-CMP-3), so a present-but-invalid cookie still renders the most-restrictive view.
 *
 * Public routes — `/`, the SEO surface (`/sitemap.xml`, `/robots.txt`, `/llms.txt`), and the
 * `/login` · `/callback` · `/logout` auth handlers — are NOT matched, so anon visitors still
 * get the full server-rendered SEO surface without a 401 blank (no SEO regression).
 *
 * The cookie name is inlined (not imported from `lib/api`) to keep the Edge bundle free of
 * any module that dynamically pulls `next/headers`; it must match `SESSION_COOKIE` there.
 */
const SESSION_COOKIE = "op_session";

export function middleware(req: NextRequest): NextResponse {
  const hasSession = Boolean(req.cookies.get(SESSION_COOKIE)?.value);
  if (hasSession) return NextResponse.next();

  const loginUrl = new URL("/login", req.url);
  loginUrl.searchParams.set("next", req.nextUrl.pathname);
  return NextResponse.redirect(loginUrl);
}

export const config = {
  // Only authenticated dashboard routes are guarded; the public SEO surface is untouched.
  matcher: ["/dashboard/:path*"],
};
