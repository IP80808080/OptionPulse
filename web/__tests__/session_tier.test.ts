/**
 * FE1.4 — server-side tier derivation gate. The browser never asserts its own tier; it is
 * resolved from the verified backend session and MUST fail closed to `anon` on any missing
 * cookie, backend error, parse error, or unrecognised tier value (B-CMP-3). A malformed or
 * elevated-looking claim can never unlock paid data. The session token is forwarded to the
 * backend only — never echoed back to the caller (B-SEC-1).
 */
import { describe, expect, it, vi } from "vitest";

import {
  ANON_SESSION,
  normalizeTier,
  resolveSessionFromToken,
} from "../lib/session";

/** Build a fake `fetch` returning a JSON body with a given status. */
function fakeFetch(status: number, body: unknown): typeof fetch {
  return vi.fn(async () =>
    new Response(JSON.stringify(body), {
      status,
      headers: { "content-type": "application/json" },
    }),
  ) as unknown as typeof fetch;
}

describe("normalizeTier — fail closed", () => {
  it("passes the three server-issued tiers", () => {
    expect(normalizeTier("founder")).toBe("founder");
    expect(normalizeTier("paid")).toBe("paid");
    expect(normalizeTier("trial")).toBe("trial");
  });

  it("collapses anything else to anon (never elevates)", () => {
    for (const bad of ["anon", "admin", "superuser", "PAID", "", null, undefined, 1, {}]) {
      expect(normalizeTier(bad)).toBe("anon");
    }
  });
});

describe("resolveSessionFromToken — fail closed", () => {
  it("returns anon and does NOT call the backend when no token is present", async () => {
    const f = vi.fn() as unknown as typeof fetch;
    expect(await resolveSessionFromToken(undefined, f)).toEqual(ANON_SESSION);
    expect(f).not.toHaveBeenCalled();
  });

  it("resolves a paid session from a 200 /auth/me", async () => {
    const f = fakeFetch(200, { user_id: "sub-123", tier: "paid" });
    const s = await resolveSessionFromToken("tok", f, "http://backend");
    expect(s).toEqual({ authenticated: true, userId: "sub-123", tier: "paid" });
  });

  it("forwards the session cookie to the backend /auth/me and nowhere else (B-SEC-1)", async () => {
    const f = fakeFetch(200, { user_id: "u", tier: "trial" });
    await resolveSessionFromToken("secret-token", f, "http://backend");
    expect(f).toHaveBeenCalledWith(
      "http://backend/auth/me",
      expect.objectContaining({
        headers: { cookie: "op_session=secret-token" },
        cache: "no-store",
      }),
    );
  });

  it("keeps userId null when the backend omits it", async () => {
    const f = fakeFetch(200, { tier: "trial" });
    const s = await resolveSessionFromToken("tok", f);
    expect(s).toEqual({ authenticated: true, userId: null, tier: "trial" });
  });

  it("fails closed to anon on a 401/403/500 backend response", async () => {
    for (const status of [401, 403, 500]) {
      const f = fakeFetch(status, { tier: "paid" });
      expect(await resolveSessionFromToken("tok", f)).toEqual(ANON_SESSION);
    }
  });

  it("fails closed to anon on an unrecognised/elevated-looking tier claim", async () => {
    const f = fakeFetch(200, { user_id: "u", tier: "superuser" });
    expect(await resolveSessionFromToken("tok", f)).toEqual(ANON_SESSION);
  });

  it("fails closed to anon when the body is not valid JSON", async () => {
    const f = vi.fn(async () =>
      new Response("<html>not json</html>", { status: 200 }),
    ) as unknown as typeof fetch;
    expect(await resolveSessionFromToken("tok", f)).toEqual(ANON_SESSION);
  });

  it("fails closed to anon when the backend is unreachable (fetch throws)", async () => {
    const f = vi.fn(async () => {
      throw new Error("ECONNREFUSED");
    }) as unknown as typeof fetch;
    expect(await resolveSessionFromToken("tok", f)).toEqual(ANON_SESSION);
  });
});
