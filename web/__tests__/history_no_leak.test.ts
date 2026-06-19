/**
 * FE3.3 — signal-history tier no-leak + window-scoped controls + defence-in-depth copy screen.
 *
 * No-leak (B-CMP-3): `selectHistoryForTier` decides server-side which window a tier receives.
 * A trial/anon selection must NEVER carry a value from the paid (live) fixture — proven by
 * asserting none of the live-only numerics appear in the serialised selection a lower tier
 * would hydrate with. (The Server Component additionally fetches `/signals/live` ONLY for
 * paid/founder, so a lower tier's value never even enters the response.)
 *
 * Window-scope (acceptance #2): `filterSignals` only ever narrows WITHIN the entitled set —
 * it can hide rows, never reveal a value the backend withheld; its option sets come from the
 * fetched window alone.
 *
 * Copy screen (acceptance #3 / B-AI-1): `screenNarrative` withholds any narrative that still
 * carries a directive token, so rendered output always passes `advice_copy_check`.
 */
import { describe, expect, it } from "vitest";

import {
  assertDescriptive,
  findAdviceViolations,
  screenNarrative,
} from "../lib/advice_copy_check";
import type { Signal } from "../components/SignalFeed";
import {
  ALL,
  dateKeyOf,
  distinct,
  filterSignals,
  selectHistoryForTier,
  type Tier,
} from "../components/SignalHistory";

// Every user-facing FE3.3 string. Keep in sync with the page / SignalHistory component.
const HISTORY_COPY = [
  // page
  "Order-flow history",
  "Signal history",
  "Browse the order-flow detections in your available window, by instrument, detection type, and date.",
  "Browsing signal history is available on a paid plan. Sign in with an active subscription to view the order-flow window.",
  "You are viewing the end-of-day window. The full real-time window is available on a paid plan.",
  // controls
  "Instrument",
  "Detection type",
  "Date",
  "All",
  // body
  "No activity matches the selected filters.",
  "in the available window.",
  "Confidence",
  // defence-in-depth withholding notice
  "Description withheld pending review.",
];

describe("B-AI-1 — FE3.3 history copy is descriptive-only", () => {
  it("contains no directive token", () => {
    expect(() => assertDescriptive(HISTORY_COPY)).not.toThrow();
  });
});

// Distinctive numerics that exist ONLY in the paid/live window.
const LIVE: Signal[] = [
  { id: "L1", timestamp: "2026-06-17T10:01:00Z", signal_type: "OI_SPIKE", symbol: "NIFTY", confidence: 91, payload: "Open interest rose to 1234567 at the 23000 strike." },
  { id: "L2", timestamp: "2026-06-16T11:02:00Z", signal_type: "PCR_EXTREME", symbol: "BANKNIFTY", confidence: 88, payload: "Put/Call ratio reached 1.73." },
];
// Different numerics for the trial EOD window.
const EOD: Signal[] = [
  { id: "E1", timestamp: "2026-06-17T18:00:00Z", signal_type: "DELIVERY_SPIKE", symbol: "NIFTY", confidence: 80, payload: "Delivery share measured at 42 percent." },
];
const LIVE_ONLY_NUMERICS = ["91", "1234567", "23000", "88", "1.73"];

function serialize(tier: Tier): string {
  return JSON.stringify(selectHistoryForTier(tier, { live: LIVE, eod: EOD }));
}

describe("selectHistoryForTier — B-CMP-3 no-leak", () => {
  it("gives paid/founder the live window", () => {
    for (const tier of ["paid", "founder"] as Tier[]) {
      const sel = selectHistoryForTier(tier, { live: LIVE, eod: EOD });
      expect(sel.mode).toBe("live");
      expect(sel.signals).toEqual(LIVE);
    }
  });

  it("gives trial ONLY the EOD window — no live/paid value leaks", () => {
    const sel = selectHistoryForTier("trial", { live: LIVE, eod: EOD });
    expect(sel.mode).toBe("eod");
    expect(sel.signals).toEqual(EOD);
    const json = serialize("trial");
    for (const n of LIVE_ONLY_NUMERICS) expect(json).not.toContain(n);
    expect(json).toContain("42"); // the entitled EOD value IS present
  });

  it("gives anon nothing — locked, no signals, no value", () => {
    const sel = selectHistoryForTier("anon", { live: LIVE, eod: EOD });
    expect(sel.mode).toBe("locked");
    expect(sel.signals).toEqual([]);
    const json = serialize("anon");
    for (const n of [...LIVE_ONLY_NUMERICS, "42", "80"]) {
      expect(json).not.toContain(n);
    }
  });
});

describe("filterSignals — narrows only within the entitled window (acceptance #2)", () => {
  it("ALL controls return the whole entitled set unchanged", () => {
    const out = filterSignals(LIVE, { instrument: ALL, signalType: ALL, date: ALL });
    expect(out).toEqual(LIVE);
  });

  it("narrowing by instrument only hides rows — never adds one", () => {
    const out = filterSignals(LIVE, { instrument: "NIFTY", signalType: ALL, date: ALL });
    expect(out).toEqual([LIVE[0]]);
    // every result is a member of the input window (no fabricated value)
    for (const s of out) expect(LIVE).toContain(s);
  });

  it("narrows by detection type and by date", () => {
    expect(
      filterSignals(LIVE, { instrument: ALL, signalType: "PCR_EXTREME", date: ALL }),
    ).toEqual([LIVE[1]]);
    expect(
      filterSignals(LIVE, { instrument: ALL, signalType: ALL, date: "2026-06-17" }),
    ).toEqual([LIVE[0]]);
  });

  it("a value absent from the window yields nothing (cannot be revealed)", () => {
    // SENSEX is not in the entitled window — no control can surface it.
    expect(
      filterSignals(LIVE, { instrument: "SENSEX", signalType: ALL, date: ALL }),
    ).toEqual([]);
  });

  it("option sets are drawn from the window only", () => {
    expect(distinct(LIVE, (s) => s.symbol || "")).toEqual(["BANKNIFTY", "NIFTY"]);
    expect(LIVE.map(dateKeyOf)).toEqual(["2026-06-17", "2026-06-16"]);
  });
});

describe("screenNarrative — defence-in-depth copy screen (acceptance #3 / B-AI-1)", () => {
  it("passes a clean descriptive narrative through unchanged", () => {
    const clean = "Open interest rose to 1234567 at the 23000 strike.";
    expect(screenNarrative(clean)).toBe(clean);
  });

  it("withholds a narrative that carries a directive token", () => {
    const dirty = "This looks bullish — you should buy NIFTY calls now.";
    const screened = screenNarrative(dirty);
    expect(screened).toBe("Description withheld pending review.");
    // the rendered substitute itself is clean
    expect(findAdviceViolations(screened)).toEqual([]);
  });

  it("returns null for an empty/absent narrative", () => {
    expect(screenNarrative(undefined)).toBeNull();
    expect(screenNarrative("")).toBeNull();
  });
});
