import { NextRequest, NextResponse } from "next/server";

import { bffFetch } from "@/lib/api";

/**
 * BFF proxy for the filter collection — FE3.2 (ADR-0027).
 *
 * `GET` lists, `POST` creates. Both proxy the FastAPI `/api/v1/filters` via `bffFetch`,
 * which forwards the httpOnly `op_session` cookie server-side — the token and `OP_API_BASE`
 * never reach the client bundle (B-SEC-1). The backend is authoritative for tier gating
 * (`require_tier('paid')`) and owner-scoping; this handler sends NO user_id (IDOR closed
 * server-side, B-CMP-3). The backend status (200/400/403) is passed through verbatim so the
 * client form can surface the 5-filter cap (400) without a second source of truth.
 */
async function passthrough(res: Response): Promise<NextResponse> {
  const body = await res.text();
  return new NextResponse(body, {
    status: res.status,
    headers: { "content-type": "application/json" },
  });
}

export async function GET(): Promise<NextResponse> {
  return passthrough(await bffFetch("/api/v1/filters"));
}

export async function POST(req: NextRequest): Promise<NextResponse> {
  const body = await req.text();
  return passthrough(
    await bffFetch("/api/v1/filters", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body,
    }),
  );
}
