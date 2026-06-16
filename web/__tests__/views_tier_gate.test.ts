/**
 * FE1.6 — dashboard views tier-gate + copy.
 *
 * No-leak (B-CMP-3): `gatePanel` carries the numeric/array `data` ONLY when the backend
 * said `status: "ok"`. A `locked` response — even one that (via a backend bug) still
 * carries a stray numeric — normalizes to empty `data`, so no restricted value can reach
 * the rendered DOM of a non-entitled tier. A missing/garbled response fails closed to
 * `coming_soon` with no value (never fabricated — B-AI-3). `isPanelEntitled` mirrors the
 * backend paid-and-above rule.
 *
 * Copy (B-AI-1): every user-facing view string is descriptive-only.
 */
import { describe, expect, it } from "vitest";

import { assertDescriptive } from "../lib/advice_copy_check";
import {
  gatePanel,
  isPanelEntitled,
  lockedPanel,
  type Tier,
} from "../components/IndicatorPanel";

// Distinctive numerics that exist ONLY in an entitled ("ok") payload.
const VIX = 14.27;
const PCR = 1.63;
const OI = 987654;
const LAST = 321.45;

describe("isPanelEntitled — paid-and-above", () => {
  it("entitles founder and paid only", () => {
    expect(isPanelEntitled("founder")).toBe(true);
    expect(isPanelEntitled("paid")).toBe(true);
    expect(isPanelEntitled("trial")).toBe(false);
    expect(isPanelEntitled("anon")).toBe(false);
    expect(isPanelEntitled("nonsense" as Tier)).toBe(false);
  });
});

describe("gatePanel — entitled path surfaces the numeric", () => {
  it("keeps scalar values on an ok panel", () => {
    const p = gatePanel({ panel: "vix", symbol: "INDIA_VIX", status: "ok", vix: VIX });
    expect(p.mode).toBe("ok");
    expect(p.data).toEqual({ vix: VIX });
  });

  it("keeps the strikes array on an ok table panel", () => {
    const p = gatePanel({
      panel: "oi",
      symbol: "NIFTY",
      status: "ok",
      strikes: [{ strike: 23000, option_type: "CE", oi: OI, oi_delta: 11 }],
    });
    expect(p.mode).toBe("ok");
    expect(Array.isArray(p.data.strikes)).toBe(true);
  });
});

describe("gatePanel — B-CMP-3 no-leak on a locked panel", () => {
  it("drops a stray scalar numeric on a locked response", () => {
    const p = gatePanel({
      panel: "pcr",
      symbol: "NIFTY",
      status: "locked",
      category: "Put/Call ratio",
      pcr: PCR, // simulated backend bug — must NOT survive
    });
    expect(p.mode).toBe("locked");
    expect(p.data).toEqual({});
    expect(JSON.stringify(p)).not.toContain(String(PCR));
    expect(p.category).toBe("Put/Call ratio"); // label is fine
  });

  it("drops stray strikes on a locked table response", () => {
    const p = gatePanel({
      panel: "option_chain",
      symbol: "NIFTY",
      status: "locked",
      category: "Option chain",
      strikes: [{ strike: 23000, option_type: "PE", oi: OI, last_price: LAST }],
    });
    expect(p.mode).toBe("locked");
    expect(p.data).toEqual({});
    const json = JSON.stringify(p);
    for (const n of [String(OI), String(LAST)]) expect(json).not.toContain(n);
  });

  it("a locked-built panel (no fetch) carries no value", () => {
    const p = lockedPanel("NIFTY", "India VIX");
    expect(p.mode).toBe("locked");
    expect(p.data).toEqual({});
  });
});

describe("gatePanel — fail-closed / no fabrication (B-AI-3)", () => {
  it("maps coming_soon, unknown status, null, and {} to coming_soon with no value", () => {
    for (const raw of [
      { panel: "vix", symbol: "INDIA_VIX", status: "coming_soon" },
      { status: "weird", vix: VIX },
      null,
      {},
    ]) {
      const p = gatePanel(raw);
      expect(p.mode).toBe("coming_soon");
      expect(p.data).toEqual({});
      expect(JSON.stringify(p)).not.toContain(String(VIX));
    }
  });

  it("treats an ok response with no payload as coming_soon", () => {
    const p = gatePanel({ panel: "vix", symbol: "INDIA_VIX", status: "ok" });
    expect(p.mode).toBe("coming_soon");
    expect(p.data).toEqual({});
  });
});

describe("B-AI-1 — FE1.6 view copy is descriptive-only", () => {
  it("contains no directive token", () => {
    const COPY = [
      "Positioning & volatility",
      "Indicators",
      "Market indicators",
      "Open interest",
      "OI heatmap",
      "Derivatives",
      "Option chain",
      "Coming soon",
      "No data is available for this view yet.",
      "This indicator is available on a paid plan.",
      "The open-interest heatmap is available on a paid plan.",
      "The option chain is available on a paid plan.",
      "India VIX",
      "Put/Call ratio",
      "Gamma exposure (total)",
      "Max pain",
      "Spot",
      "Divergence (points)",
      "Strike",
      "Type",
      "Last price",
      "IV",
      "Change",
    ];
    expect(() => assertDescriptive(COPY)).not.toThrow();
  });
});
