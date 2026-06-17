/**
 * Delivery-preferences dashboard route (Server Component) — FE3.4 (ADR-0027).
 *
 * Tier is resolved SERVER-SIDE (`getSession()`). Only a paid/founder session
 * (`isPrefsEntitled`) renders the read-only channel state + daily-cap value; a trial/anon
 * caller gets the locked teaser, decided server-side — no channel state enters a locked
 * caller's response/DOM/hydration (B-CMP-3). The view is entirely read-only: there is no
 * writable-preferences backend (out of FE3 scope, ADR-0027), so no client write path exists.
 */
import { getSession } from "@/lib/session";
import { LockedPanel } from "@/components/LockedPanel";
import {
  DeliveryPreferences,
  isPrefsEntitled,
} from "@/components/DeliveryPreferences";

// Tier-specific + per-user → never statically cached.
export const dynamic = "force-dynamic";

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

export default async function PreferencesPage() {
  const { tier } = await getSession();

  return (
    <main style={styles.main}>
      <p style={styles.kicker}>Alert management</p>
      <h1 style={styles.h1}>Delivery preferences</h1>
      <p style={styles.lede}>
        Where your alerts are delivered and your current plan limits.
      </p>

      {isPrefsEntitled(tier) ? (
        <DeliveryPreferences tier={tier} />
      ) : (
        <LockedPanel
          category="Delivery preferences"
          note="Delivery preferences are available on a paid plan. Sign in with an active subscription to view your channels and limits."
        />
      )}
    </main>
  );
}
