"use client";

/**
 * Live signal-feed view (client) — FE1.5.
 *
 * Renders the tier-entitled feed and, for the live (paid/founder) mode, subscribes to the
 * FE1.2 SSE stream and prepends new descriptive events. Connection drops show a NON-BLOCKING
 * "Reconnecting…" status while existing rows stay on screen (acceptance #3).
 *
 * Tier gating is decided SERVER-SIDE by `selectFeedForTier` (called in the Server Component)
 * — a trial/anon caller never receives the live (paid) feed, so its props/hydration JSON
 * cannot carry a restricted numeric (B-CMP-3). This component only renders what it was given.
 *
 * Copy is descriptive-only (B-AI-1): field labels and statuses describe observed activity;
 * the per-event narrative (`payload`) is already advice-filtered upstream (P2.4/P2.5).
 */
import { useEffect, useState } from "react";

import { openSignalStream, type StreamStatus } from "../lib/sse";

import { ConnectionStatus } from "./ConnectionStatus";

/** The descriptive-only public subset the backend serialises over SSE/REST. */
export interface Signal {
  id?: string | number;
  timestamp?: string;
  signal_type?: string;
  symbol?: string;
  underlying_index?: string;
  confidence?: number;
  tier_min?: number;
  payload?: string;
}

export type Tier = "founder" | "paid" | "trial" | "anon";

export interface FeedSelection {
  /** `live` → paid/founder stream; `eod` → trial top-3 static; `locked` → no data. */
  mode: "live" | "eod" | "locked";
  signals: Signal[];
}

/**
 * Decide, SERVER-SIDE, which feed a tier is entitled to. Paid/founder get the live feed;
 * trial gets the EOD top-3 ONLY (never the live/paid feed); everyone else gets nothing.
 * Pure → unit-tested as the B-CMP-3 no-leak guarantee (a lower tier's selection can never
 * carry a live/paid numeric).
 */
export function selectFeedForTier(
  tier: Tier,
  feeds: { live: Signal[]; eod: Signal[] },
): FeedSelection {
  if (tier === "founder" || tier === "paid") {
    return { mode: "live", signals: feeds.live };
  }
  if (tier === "trial") {
    return { mode: "eod", signals: feeds.eod };
  }
  return { mode: "locked", signals: [] };
}

const MAX_ROWS = 100;

function SignalRow({ signal }: { signal: Signal }) {
  const symbol = signal.symbol || signal.underlying_index || "—";
  const type = (signal.signal_type || "").replace(/_/g, " ");
  return (
    <li
      style={{
        borderTop: "1px solid #e5e5e5",
        padding: "12px 0",
        display: "grid",
        gridTemplateColumns: "minmax(120px, 1fr) auto",
        gap: 8,
      }}
    >
      <div>
        <p style={{ margin: 0, fontWeight: 600, fontSize: 14 }}>
          <span style={{ color: "#E4002B" }}>{symbol}</span>
          {type ? ` · ${type}` : ""}
        </p>
        {signal.payload ? (
          <p style={{ margin: "4px 0 0", fontSize: 13, color: "#444444" }}>
            {signal.payload}
          </p>
        ) : null}
      </div>
      <div style={{ textAlign: "right", fontSize: 13, color: "#666666" }}>
        {typeof signal.confidence === "number" ? (
          <p style={{ margin: 0 }}>Confidence {signal.confidence}</p>
        ) : null}
        {signal.timestamp ? (
          <p style={{ margin: "4px 0 0" }}>{signal.timestamp}</p>
        ) : null}
      </div>
    </li>
  );
}

export function SignalFeed({
  initial,
  live,
}: {
  initial: Signal[];
  live: boolean;
}) {
  const [signals, setSignals] = useState<Signal[]>(initial);
  const [status, setStatus] = useState<StreamStatus>(
    live ? "connecting" : "closed",
  );

  useEffect(() => {
    if (!live) return;
    const stream = openSignalStream({
      onSignal: (data) => {
        const s = data as Signal;
        setSignals((prev) => [s, ...prev].slice(0, MAX_ROWS));
      },
      onStatus: setStatus,
    });
    return () => stream.close();
  }, [live]);

  return (
    <section aria-label="Signal feed">
      {live ? <ConnectionStatus status={status} /> : null}
      {signals.length === 0 ? (
        <p style={{ fontSize: 14, color: "#666666" }}>
          No activity to show yet.
        </p>
      ) : (
        <ol style={{ listStyle: "none", margin: 0, padding: 0 }}>
          {signals.map((s, i) => (
            <SignalRow key={s.id ?? i} signal={s} />
          ))}
        </ol>
      )}
    </section>
  );
}
