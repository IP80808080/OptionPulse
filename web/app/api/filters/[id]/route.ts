import { NextRequest, NextResponse } from "next/server";

import { bffFetch } from "@/lib/api";

/**
 * BFF proxy for a single filter — FE3.2 (ADR-0027).
 *
 * `PUT` edits, `DELETE` removes. Both proxy `/api/v1/filters/{id}` via `bffFetch` (cookie +
 * `OP_API_BASE` server-side only, B-SEC-1). The backend owner-scopes by the verified session
 * user_id (`WHERE id AND user_id`) — editing/deleting another user's filter returns 404, and
 * this handler forwards no user_id (IDOR closed server-side, B-CMP-3). The 404/400/403 status
 * is passed through verbatim.
 */
async function passthrough(res: Response): Promise<NextResponse> {
  const body = await res.text();
  return new NextResponse(body, {
    status: res.status,
    headers: { "content-type": "application/json" },
  });
}

function encodeId(id: string): string {
  return encodeURIComponent(id);
}

export async function PUT(
  req: NextRequest,
  ctx: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const { id } = await ctx.params;
  const body = await req.text();
  return passthrough(
    await bffFetch(`/api/v1/filters/${encodeId(id)}`, {
      method: "PUT",
      headers: { "content-type": "application/json" },
      body,
    }),
  );
}

export async function DELETE(
  _req: NextRequest,
  ctx: { params: Promise<{ id: string }> },
): Promise<NextResponse> {
  const { id } = await ctx.params;
  return passthrough(
    await bffFetch(`/api/v1/filters/${encodeId(id)}`, { method: "DELETE" }),
  );
}
