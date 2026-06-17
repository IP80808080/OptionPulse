/**
 * Delivery-preferences view (read-only) — FE3.4 (ADR-0027).
 *
 * Surfaces the subscriber's delivery channel state and the paid emailer's daily cap as
 * READ-ONLY values. There is no writable-preferences backend (out of FE3 scope, ADR-0027),
 * so every control is disabled — there is NO client write path to a non-existent endpoint
 * (no dead 404). The state is derived purely from the server-resolved tier (B-CMP-3): the
 * delivery backend (P3.2 email, P3.3 Telegram) enrols paid/founder into those channels, so a
 * paid/founder caller sees them enabled; trial/anon never reach this component (the page shows
 * the locked teaser). A plain Server Component — no `'use client'`, no client payload.
 *
 * Copy is descriptive-only (B-AI-1): channel names and the cap value describe configuration,
 * never advice. `DAILY_EMAIL_CAP` mirrors the backend `MAX_EMAILS_PER_DAY_PER_SUBSCRIBER`.
 */

/** Mirrors `services/delivery/email/paid_alert_emailer.py::MAX_EMAILS_PER_DAY_PER_SUBSCRIBER`.
 *  The backend stays authoritative; this is a display value only. */
export const DAILY_EMAIL_CAP = 20;

export type PrefTier = "founder" | "paid" | "trial" | "anon";

/** Only an active paid subscriber (or the founder) sees the preferences view (B-CMP-3).
 *  Mirrors the backend `require_tier('paid')`; trial/anon get the locked teaser. */
export function isPrefsEntitled(tier: PrefTier): boolean {
  return tier === "founder" || tier === "paid";
}

export interface ChannelState {
  /** Stable id for keys/tests. */
  id: "email" | "telegram";
  label: string;
  /** Descriptive enrolled-state line — never a directive. */
  detail: string;
  enabled: boolean;
}

/**
 * Derive the read-only channel state from the server-resolved tier. Paid and founder are
 * enrolled by the delivery backend into the email digest (P3.2) and the paid Telegram channel
 * (P3.3); the founder additionally has no per-day email cap (the cap applies to the paid
 * emailer). Pure → unit-tested. Returns an empty list for an unentitled tier (the page never
 * calls it for trial/anon, so no channel state can reach a locked caller — B-CMP-3).
 */
export function deliveryStateForTier(tier: PrefTier): ChannelState[] {
  if (!isPrefsEntitled(tier)) return [];
  const dailyEmail =
    tier === "founder"
      ? "Email alerts are enabled with no daily limit."
      : `Email alerts are enabled, up to ${DAILY_EMAIL_CAP} per day.`;
  return [
    { id: "email", label: "Email alerts", detail: dailyEmail, enabled: true },
    {
      id: "telegram",
      label: "Telegram channel",
      detail: "You are enrolled in the members Telegram channel.",
      enabled: true,
    },
  ];
}

const styles: Record<string, React.CSSProperties> = {
  list: { listStyle: "none", margin: 0, padding: 0 },
  row: {
    borderTop: "1px solid #e5e5e5",
    padding: "16px 0",
    display: "grid",
    gridTemplateColumns: "1fr auto",
    gap: 12,
    alignItems: "center",
  },
  label: { margin: 0, fontWeight: 600, fontSize: 15 },
  detail: { margin: "4px 0 0", fontSize: 13, color: "#444444" },
  state: {
    fontSize: 12,
    textTransform: "uppercase",
    letterSpacing: "0.08em",
    fontWeight: 600,
    color: "#E4002B",
  },
  note: { fontSize: 13, color: "#666666", margin: "20px 0 0" },
};

/** A read-only state pill. Not an interactive toggle — there is no write backend, so it is a
 *  plain text indicator, never a disabled control. */
function StatePill({ enabled }: { enabled: boolean }) {
  return (
    <span style={{ ...styles.state, color: enabled ? "#E4002B" : "#999999" }}>
      {enabled ? "On" : "Off"}
    </span>
  );
}

export function DeliveryPreferences({ tier }: { tier: PrefTier }) {
  const channels = deliveryStateForTier(tier);
  return (
    <section aria-label="Delivery preferences">
      <ul style={styles.list}>
        {channels.map((c) => (
          <li key={c.id} style={styles.row}>
            <div>
              <p style={styles.label}>{c.label}</p>
              <p style={styles.detail}>{c.detail}</p>
            </div>
            <StatePill enabled={c.enabled} />
          </li>
        ))}
      </ul>
      <p style={styles.note}>
        Delivery channels are managed for your plan. These settings are shown for reference and
        cannot be changed here.
      </p>
    </section>
  );
}
