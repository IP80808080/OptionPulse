"use client";

/**
 * Connection-status indicator (client) — FE1.5. Renders the SSE wrapper's state as an
 * ARIA live region so a screen reader announces a degraded/reconnecting feed without a
 * visual-only cue. The reconnecting state is NON-BLOCKING — it never hides the existing
 * signal rows (acceptance #3).
 */
import type { StreamStatus } from "../lib/sse";

const LABEL: Record<StreamStatus, string> = {
  connecting: "Connecting…",
  open: "Live",
  reconnecting: "Reconnecting…",
  closed: "Disconnected",
};

// `open` uses the single red accent (active state); degraded states are muted neutrals.
const COLOR: Record<StreamStatus, string> = {
  connecting: "#666666",
  open: "#E4002B",
  reconnecting: "#946200",
  closed: "#666666",
};

export function ConnectionStatus({ status }: { status: StreamStatus }) {
  return (
    <p
      role="status"
      aria-live="polite"
      style={{
        margin: "0 0 12px",
        fontSize: 12,
        textTransform: "uppercase",
        letterSpacing: "0.08em",
        fontWeight: 600,
        color: COLOR[status],
      }}
    >
      <span
        aria-hidden="true"
        style={{
          display: "inline-block",
          width: 8,
          height: 8,
          borderRadius: "50%",
          background: COLOR[status],
          marginRight: 8,
        }}
      />
      {LABEL[status]}
    </p>
  );
}
