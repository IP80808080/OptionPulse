/**
 * Signal-feed dashboard route (Server Component) — FE1.5.
 *
 * Tier is resolved SERVER-SIDE (`getSession()`); the page fetches ONLY the feed the tier is
 * entitled to — a trial/anon caller never even requests `/api/v1/signals/live`, so no paid
 * numeric can enter the response, the rendered DOM, or the hydration JSON (B-CMP-3). The
 * tier→feed decision is the pure `selectFeedForTier`, unit-tested for no-leak.
 *
 * `middleware.ts` redirects a NO-cookie visitor to `/login`; a cookie-bearing session whose
 * tier resolves to `anon` (lapsed / unentitled, fail-closed) still reaches here and gets the
 * locked teaser — decided server-side, never a 401 blank.
 */
import { bffFetch } from "@/lib/api";
import { getSession } from "@/lib/session";
import { LockedPanel } from "@/components/LockedPanel";
import {
  selectFeedForTier,
  SignalFeed,
  type Signal,
} from "@/components/SignalFeed";

// Tier-specific + live → never statically cached.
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
  h1: { fontSize: 32, lineHeight: 1.15, fontWeight: 700, margin: "8px 0 24px" },
  locked: { marginTop: 24 },
};

export default async function FeedPage() {
  const { tier } = await getSession();

  // Fetch ONLY the entitled feed. Live is requested for paid/founder ONLY (B-CMP-3).
  const live =
    tier === "founder" || tier === "paid"
      ? await fetchSignals("/api/v1/signals/live?limit=20")
      : [];
  const eod = tier === "trial" ? await fetchSignals("/api/v1/signals/eod") : [];

  const selection = selectFeedForTier(tier, { live, eod });

  return (
    <main style={styles.main}>
      <p style={styles.kicker}>Order-flow activity</p>
      <h1 style={styles.h1}>Signal feed</h1>

      {selection.mode === "locked" ? (
        <LockedPanel
          category="Live signal feed"
          note="The live order-flow feed is available on a paid plan. Sign in with an active subscription to view real-time activity."
        />
      ) : (
        <SignalFeed initial={selection.signals} live={selection.mode === "live"} />
      )}

      {selection.mode === "eod" ? (
        <div style={styles.locked}>
          <LockedPanel
            category="Live signal feed"
            note="You are viewing the end-of-day top-3. The live real-time feed is available on a paid plan."
          />
        </div>
      ) : null}
    </main>
  );
}
