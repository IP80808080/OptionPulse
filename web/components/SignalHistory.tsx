"use client";

/**
 * Signal-history browse view (client) — FE3.3.
 *
 * Browse / narrow the tier-entitled signal window. The tier→window decision is made
 * SERVER-SIDE (`selectHistoryForTier`, called in the Server Component): paid/founder receive
 * the live window, trial receives the EOD window, everyone else receives nothing — so a lower
 * tier's props / hydration JSON can never carry a paid signal value (B-CMP-3). This component
 * only renders, and filters WITHIN, what it was handed; the instrument / detection-type / date
 * controls can never surface a value the backend withheld (they operate over the fetched set
 * only — no backend search params exist; a server-side history query is a future addition).
 *
 * Copy is descriptive-only (B-AI-1). Each row's narrative is already advice-filtered upstream
 * (P2.4/P2.5); as defence-in-depth this view re-screens it through `advice_copy_check` before
 * render and withholds any string that still carries a directive token — it is never shown raw.
 */
import { useMemo, useState } from "react";

import { findAdviceViolations } from "../lib/advice_copy_check";
import { signalLabel } from "./FilterBuilder";
import type { Signal } from "./SignalFeed";

export type Tier = "founder" | "paid" | "trial" | "anon";

export interface HistorySelection {
  /** `live` → paid/founder window; `eod` → trial window; `locked` → no data. */
  mode: "live" | "eod" | "locked";
  signals: Signal[];
}

/**
 * Decide, SERVER-SIDE, which signal window a tier may browse. Paid/founder get the live
 * window; trial gets the EOD window ONLY (never the live/paid window); everyone else gets
 * nothing. Pure → unit-tested as the B-CMP-3 no-leak guarantee (a lower tier's selection can
 * never carry a live/paid value).
 */
export function selectHistoryForTier(
  tier: Tier,
  windows: { live: Signal[]; eod: Signal[] },
): HistorySelection {
  if (tier === "founder" || tier === "paid") {
    return { mode: "live", signals: windows.live };
  }
  if (tier === "trial") {
    return { mode: "eod", signals: windows.eod };
  }
  return { mode: "locked", signals: [] };
}

/** The default "no narrowing" sentinel for every control. */
export const ALL = "all";

export interface HistoryControls {
  instrument: string;
  signalType: string;
  date: string;
}

const symbolOf = (s: Signal): string => s.symbol || s.underlying_index || "";

/** The calendar day a signal belongs to (YYYY-MM-DD), derived from its timestamp. */
export function dateKeyOf(s: Signal): string {
  return typeof s.timestamp === "string" ? s.timestamp.slice(0, 10) : "";
}

/**
 * Narrow the ALREADY-FETCHED window by the chosen controls. Every predicate is a membership
 * test over values present in the entitled set — it can only ever HIDE rows, never reveal a
 * value the backend withheld (B-CMP-3). `ALL` (or empty) means "do not narrow on this axis".
 */
export function filterSignals(
  signals: Signal[],
  controls: HistoryControls,
): Signal[] {
  return signals.filter((s) => {
    if (controls.instrument !== ALL && symbolOf(s) !== controls.instrument) {
      return false;
    }
    if (
      controls.signalType !== ALL &&
      (s.signal_type || "") !== controls.signalType
    ) {
      return false;
    }
    if (controls.date !== ALL && dateKeyOf(s) !== controls.date) return false;
    return true;
  });
}

/** Sorted, de-duplicated, non-empty values for one axis — the option set for its control. */
export function distinct(signals: Signal[], pick: (s: Signal) => string): string[] {
  const set = new Set<string>();
  for (const s of signals) {
    const v = pick(s);
    if (v) set.add(v);
  }
  return [...set].sort();
}

/**
 * Defence-in-depth narrative screen (B-AI-1). The backend already advice-filters narratives,
 * but this view NEVER renders one blindly: if any directive token survives, the narrative is
 * withheld and replaced with a neutral notice, so the rendered output always passes the copy
 * gate. Returns `null` for an empty/withheld narrative (the row then shows no description).
 */
export function screenNarrative(text: string | undefined): string | null {
  if (!text) return null;
  if (findAdviceViolations(text).length > 0) {
    return "Description withheld pending review.";
  }
  return text;
}

const styles: Record<string, React.CSSProperties> = {
  controls: {
    display: "flex",
    flexWrap: "wrap",
    gap: 12,
    margin: "0 0 20px",
  },
  field: { display: "flex", flexDirection: "column", gap: 4, fontSize: 13 },
  label: {
    textTransform: "uppercase",
    letterSpacing: "0.08em",
    fontSize: 11,
    color: "#666666",
    fontWeight: 600,
  },
  select: {
    padding: "8px 10px",
    border: "1px solid #d4d4d4",
    borderRadius: 4,
    fontSize: 14,
    minWidth: 160,
    background: "#ffffff",
  },
  empty: { fontSize: 14, color: "#666666" },
  count: { fontSize: 13, color: "#666666", margin: "0 0 12px" },
};

function HistoryRow({ signal }: { signal: Signal }) {
  const symbol = symbolOf(signal) || "—";
  const type = signal.signal_type ? signalLabel(signal.signal_type) : "";
  const narrative = screenNarrative(signal.payload);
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
        {narrative ? (
          <p style={{ margin: "4px 0 0", fontSize: 13, color: "#444444" }}>
            {narrative}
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

function Control({
  label,
  value,
  options,
  optionLabel,
  onChange,
}: {
  label: string;
  value: string;
  options: string[];
  optionLabel?: (v: string) => string;
  onChange: (v: string) => void;
}) {
  return (
    <label style={styles.field}>
      <span style={styles.label}>{label}</span>
      <select
        style={styles.select}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        <option value={ALL}>All</option>
        {options.map((o) => (
          <option key={o} value={o}>
            {optionLabel ? optionLabel(o) : o}
          </option>
        ))}
      </select>
    </label>
  );
}

export function SignalHistory({ initial }: { initial: Signal[] }) {
  const [controls, setControls] = useState<HistoryControls>({
    instrument: ALL,
    signalType: ALL,
    date: ALL,
  });

  // Option sets are derived from the ENTITLED window only — a control can never offer a value
  // the backend did not serialise for this tier (B-CMP-3).
  const instruments = useMemo(() => distinct(initial, symbolOf), [initial]);
  const types = useMemo(
    () => distinct(initial, (s) => s.signal_type || ""),
    [initial],
  );
  const dates = useMemo(() => distinct(initial, dateKeyOf), [initial]);

  const rows = useMemo(
    () => filterSignals(initial, controls),
    [initial, controls],
  );

  return (
    <section aria-label="Signal history">
      <div style={styles.controls}>
        <Control
          label="Instrument"
          value={controls.instrument}
          options={instruments}
          onChange={(instrument) => setControls((c) => ({ ...c, instrument }))}
        />
        <Control
          label="Detection type"
          value={controls.signalType}
          options={types}
          optionLabel={signalLabel}
          onChange={(signalType) => setControls((c) => ({ ...c, signalType }))}
        />
        <Control
          label="Date"
          value={controls.date}
          options={dates}
          onChange={(date) => setControls((c) => ({ ...c, date }))}
        />
      </div>

      {rows.length === 0 ? (
        <p style={styles.empty}>No activity matches the selected filters.</p>
      ) : (
        <>
          <p style={styles.count}>
            Showing {rows.length} of {initial.length} in the available window.
          </p>
          <ol style={{ listStyle: "none", margin: 0, padding: 0 }}>
            {rows.map((s, i) => (
              <HistoryRow key={s.id ?? i} signal={s} />
            ))}
          </ol>
        </>
      )}
    </section>
  );
}
