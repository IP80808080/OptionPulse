/**
 * Signal-history browse route (Server Component) — FE3.3.
 *
 * Tier is resolved SERVER-SIDE (`getSession()`); the page fetches ONLY the window the tier is
 * entitled to — paid/founder read `/api/v1/signals/live`, trial reads `/signals/eod`, and a
 * locked (anon) caller fetches NOTHING. So no paid signal value can enter a lower tier's
 * response, DOM, or hydration JSON (B-CMP-3). The tier→window decision is the pure
 * `selectHistoryForTier`, unit-tested for no-leak.
 *
 * A backend non-200 / network / parse error degrades to an empty window (the FE1 `gatePanel`
 * pattern) — never a crash and never directive copy.
 */
import { bffFetch } from "@/lib/api";
import { screenNarrative } from "@/lib/advice_copy_check";
import { getSession } from "@/lib/session";
import { LockedPanel } from "@/components/LockedPanel";
import {
  selectHistoryForTier,
  SignalHistory,
} from "@/components/SignalHistory";
import type { Signal } from "@/components/SignalFeed";

// Tier-specific + per-user → never statically cached.
export const dynamic = "force-dynamic";

async function fetchSignals(path: string): Promise<Signal[]> {
  try {
    const res = await bffFetch(path);
    if (!res.ok) return [];
    const data: unknown = await res.json();
    const signals = (data as { signals?: unknown })?.signals;
    return Array.isArray(signals) ? (signals as Signal[]) : [];
  } catch {
    return [];
  }
}

const styles: Record<string, React.CSSProperties> = {
  main: { maxWidth: 880, margin: "0 auto", padding: "48px 24px" },
  kicker: {
    textTransform: "uppercase",
    letterSpacing: "0.12em",
    fontSize: 13,
    color: "#E4002B",
    fontWeight: 600,
    margin: 0,
  },
  h1: { fontSize: 32, lineHeight: 1.15, fontWeight: 700, margin: "8px 0 8px" },
  lede: { fontSize: 15, color: "#444444", margin: "0 0 24px" },
};

export default async function HistoryPage() {
  const { tier } = await getSession();

  // Fetch ONLY the entitled window. Live is requested for paid/founder ONLY (B-CMP-3); trial
  // gets EOD only; anon fetches nothing.
  const live =
    tier === "founder" || tier === "paid"
      ? await fetchSignals("/api/v1/signals/live?limit=100")
      : [];
  const eod = tier === "trial" ? await fetchSignals("/api/v1/signals/eod") : [];

  const selection = selectHistoryForTier(tier, { live, eod });

  // BUG-F3: screen every narrative SERVER-SIDE before it reaches the client. The raw
  // `payload` would otherwise sit in the hydration JSON before the client backstop runs,
  // so a directive narrative could ship in the DOM payload even if never rendered. Screen
  // here so only descriptive (or withheld) text crosses to the client (B-AI-1).
  const screened = {
    ...selection,
    signals: selection.signals.map((s) => ({
      ...s,
      payload: screenNarrative(s.payload) ?? "",
    })),
  };

  return (
    <main style={styles.main}>
      <p style={styles.kicker}>Order-flow history</p>
      <h1 style={styles.h1}>Signal history</h1>
      <p style={styles.lede}>
        Browse the order-flow detections in your available window, by instrument, detection
        type, and date.
      </p>

      {selection.mode === "locked" ? (
        <LockedPanel
          category="Signal history"
          note="Browsing signal history is available on a paid plan. Sign in with an active subscription to view the order-flow window."
        />
      ) : (
        <SignalHistory initial={screened.signals} />
      )}

      {selection.mode === "eod" ? (
        <div style={{ marginTop: 24 }}>
          <LockedPanel
            category="Signal history"
            note="You are viewing the end-of-day window. The full real-time window is available on a paid plan."
          />
        </div>
      ) : null}
    </main>
  );
}
