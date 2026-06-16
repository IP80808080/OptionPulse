/**
 * FE1.5 — tier no-leak + SSE resilience.
 *
 * No-leak (B-CMP-3): `selectFeedForTier` decides server-side which feed a tier receives.
 * A trial/anon selection must NEVER carry a value from the paid (live) fixture — proven by
 * asserting none of the live-only numerics appear in the serialised selection a lower tier
 * would hydrate with. (The Server Component additionally fetches `/signals/live` ONLY for
 * paid/founder, so a lower tier's numeric never even enters the response.)
 *
 * Resilience (acceptance #3): the SSE wrapper parses `signal` frames, reconnects on error
 * with exponential backoff, and stops cleanly on `close()`.
 */
import { describe, expect, it, vi } from "vitest";

import { assertDescriptive } from "../lib/advice_copy_check";
import {
  selectFeedForTier,
  type Signal,
  type Tier,
} from "../components/SignalFeed";
import { backoffDelay, openSignalStream, type StreamStatus } from "../lib/sse";

// Every user-facing string the FE1.5 components render. The FE1.3 copy gate scans only
// lib/seo.ts; these component strings are the first outside it, so assert them here to keep
// B-AI-1 (descriptive-only) under CI for the feed view. Keep in sync with the components.
const FEED_COPY = [
  "Order-flow activity",
  "Signal feed",
  "No activity to show yet",
  "Confidence",
  "Connecting…",
  "Live",
  "Reconnecting…",
  "Disconnected",
  "Locked",
  "Live signal feed",
  "The live order-flow feed is available on a paid plan. Sign in with an active subscription to view real-time activity.",
  "You are viewing the end-of-day top-3. The live real-time feed is available on a paid plan.",
];

describe("B-AI-1 — FE1.5 feed copy is descriptive-only", () => {
  it("contains no directive token", () => {
    expect(() => assertDescriptive(FEED_COPY)).not.toThrow();
  });
});

// Distinctive numerics that exist ONLY in the paid/live feed.
const LIVE: Signal[] = [
  { id: "L1", signal_type: "OI_SPIKE", symbol: "NIFTY", confidence: 91, payload: "Open interest rose to 1234567 at the 23000 strike." },
  { id: "L2", signal_type: "PCR_EXTREME", symbol: "BANKNIFTY", confidence: 88, payload: "Put/Call ratio reached 1.73." },
];
// Different numerics for the trial EOD feed.
const EOD: Signal[] = [
  { id: "E1", signal_type: "DELIVERY_SPIKE", symbol: "NIFTY", confidence: 80, payload: "Delivery share measured at 42 percent." },
];
const LIVE_ONLY_NUMERICS = ["91", "1234567", "23000", "88", "1.73"];

function serialize(tier: Tier): string {
  return JSON.stringify(selectFeedForTier(tier, { live: LIVE, eod: EOD }));
}

describe("selectFeedForTier — B-CMP-3 no-leak", () => {
  it("gives paid/founder the live feed", () => {
    for (const tier of ["paid", "founder"] as Tier[]) {
      const sel = selectFeedForTier(tier, { live: LIVE, eod: EOD });
      expect(sel.mode).toBe("live");
      expect(sel.signals).toEqual(LIVE);
    }
  });

  it("gives trial ONLY the EOD feed — no live/paid numeric leaks", () => {
    const sel = selectFeedForTier("trial", { live: LIVE, eod: EOD });
    expect(sel.mode).toBe("eod");
    expect(sel.signals).toEqual(EOD);
    const json = serialize("trial");
    for (const n of LIVE_ONLY_NUMERICS) expect(json).not.toContain(n);
    expect(json).toContain("42"); // the entitled EOD value IS present
  });

  it("gives anon nothing — locked, no signals, no numeric", () => {
    const sel = selectFeedForTier("anon", { live: LIVE, eod: EOD });
    expect(sel.mode).toBe("locked");
    expect(sel.signals).toEqual([]);
    const json = serialize("anon");
    for (const n of [...LIVE_ONLY_NUMERICS, "42", "80"]) {
      expect(json).not.toContain(n);
    }
  });
});

// ── SSE wrapper ─────────────────────────────────────────────────────────────────────

type Listener = (ev: { data?: string; lastEventId?: string }) => void;

/** Minimal driveable EventSource fake. */
class FakeEventSource {
  static instances: FakeEventSource[] = [];
  listeners: Record<string, Listener[]> = {};
  closed = false;
  constructor(public url: string) {
    FakeEventSource.instances.push(this);
  }
  addEventListener(type: string, fn: Listener) {
    (this.listeners[type] ??= []).push(fn);
  }
  emit(type: string, ev: { data?: string; lastEventId?: string } = {}) {
    for (const fn of this.listeners[type] ?? []) fn(ev);
  }
  close() {
    this.closed = true;
  }
}

/** Manual timer queue so reconnect scheduling is deterministic. */
function makeScheduler() {
  const queue: Array<{ cb: () => void; ms: number }> = [];
  return {
    setT: (cb: () => void, ms: number) => {
      queue.push({ cb, ms });
      return queue.length - 1;
    },
    clearT: () => {},
    flush: () => {
      const pending = queue.splice(0);
      for (const t of pending) t.cb();
      return pending;
    },
    queue,
  };
}

describe("backoffDelay", () => {
  it("grows exponentially and caps", () => {
    expect(backoffDelay(0, 1000, 2, 30000)).toBe(1000);
    expect(backoffDelay(1, 1000, 2, 30000)).toBe(2000);
    expect(backoffDelay(3, 1000, 2, 30000)).toBe(8000);
    expect(backoffDelay(10, 1000, 2, 30000)).toBe(30000); // capped
  });
});

describe("openSignalStream", () => {
  it("reports connecting, then open, and parses signal frames", () => {
    FakeEventSource.instances = [];
    const onSignal = vi.fn();
    const statuses: StreamStatus[] = [];
    openSignalStream({
      onSignal,
      onStatus: (s) => statuses.push(s),
      EventSourceCtor: FakeEventSource as never,
    });
    const es = FakeEventSource.instances[0];
    es.emit("open");
    es.emit("signal", { data: JSON.stringify({ id: "x", confidence: 90 }), lastEventId: "x" });
    expect(statuses).toEqual(["connecting", "open"]);
    expect(onSignal).toHaveBeenCalledWith({ id: "x", confidence: 90 });
  });

  it("ignores a malformed frame without dropping the stream", () => {
    FakeEventSource.instances = [];
    const onSignal = vi.fn();
    openSignalStream({ onSignal, EventSourceCtor: FakeEventSource as never });
    FakeEventSource.instances[0].emit("signal", { data: "{not json" });
    expect(onSignal).not.toHaveBeenCalled();
  });

  it("reconnects on error with backoff and resumes Last-Event-ID", () => {
    FakeEventSource.instances = [];
    const sch = makeScheduler();
    const statuses: StreamStatus[] = [];
    openSignalStream({
      onSignal: vi.fn(),
      onStatus: (s) => statuses.push(s),
      EventSourceCtor: FakeEventSource as never,
      setTimeoutImpl: sch.setT,
      clearTimeoutImpl: sch.clearT,
      backoff: { baseMs: 1000, factor: 2, capMs: 30000 },
    });
    const first = FakeEventSource.instances[0];
    first.emit("open");
    first.emit("signal", { data: JSON.stringify({ id: "42" }), lastEventId: "42" });
    first.emit("error");
    expect(first.closed).toBe(true);
    expect(sch.queue[0].ms).toBe(1000); // first reconnect after base backoff
    sch.flush();
    const second = FakeEventSource.instances[1];
    expect(second).toBeDefined();
    expect(second.url).toContain("lastEventId=42"); // resume continuity
    expect(statuses).toContain("reconnecting");
  });

  it("close() stops reconnecting and reports closed", () => {
    FakeEventSource.instances = [];
    const sch = makeScheduler();
    const statuses: StreamStatus[] = [];
    const handle = openSignalStream({
      onSignal: vi.fn(),
      onStatus: (s) => statuses.push(s),
      EventSourceCtor: FakeEventSource as never,
      setTimeoutImpl: sch.setT,
      clearTimeoutImpl: sch.clearT,
    });
    handle.close();
    FakeEventSource.instances[0].emit("error"); // after close → no reconnect
    expect(sch.queue.length).toBe(0);
    expect(statuses[statuses.length - 1]).toBe("closed");
  });
});
