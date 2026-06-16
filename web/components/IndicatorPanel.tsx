/**
 * Indicator panel + the shared tier-gate normalizer — FE1.6.
 *
 * `gatePanel` maps a raw `/api/v1/dashboard/*` response (the backend `gate_panel` shape:
 * `{status: "ok"|"locked"|"coming_soon", …}`) to a discriminated view. The numeric/array
 * `data` payload is carried ONLY when `status === "ok"` — a `locked` or malformed/error
 * response yields an empty `data`, so a restricted value cannot reach the rendered DOM even
 * if the backend mislabels a payload (defense-in-depth on B-CMP-3). A missing/garbled
 * response fails closed to `coming_soon` (never a fabricated number — B-AI-3).
 *
 * The whole FE1.6 view surface is server-rendered (no "use client"): a locked tier ships
 * ZERO client payload for these panels.
 */
import { ComingSoon } from "./ComingSoon";
import { LockedPanel } from "./LockedPanel";

export type Tier = "founder" | "paid" | "trial" | "anon";

/** Real-time dashboard panels are paid-and-above (mirrors backend `PANEL_MIN_TIER`). */
export function isPanelEntitled(tier: Tier): boolean {
  return tier === "founder" || tier === "paid";
}

export type GateMode = "ok" | "locked" | "coming_soon";

export interface GatedPanel {
  mode: GateMode;
  symbol: string;
  category: string;
  /** Numeric/array payload — populated ONLY when `mode === "ok"`. */
  data: Record<string, unknown>;
}

/** Build a locked panel WITHOUT fetching (used when the caller's tier is not entitled). */
export function lockedPanel(symbol: string, category: string): GatedPanel {
  return { mode: "locked", symbol, category, data: {} };
}

/** Normalize a raw backend response, failing closed. Pure → unit-tested for no-leak. */
export function gatePanel(raw: unknown): GatedPanel {
  const r = (raw ?? {}) as Record<string, unknown>;
  const symbol = typeof r.symbol === "string" ? r.symbol : "";
  const category = typeof r.category === "string" ? r.category : "";
  if (r.status === "ok") {
    const data: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(r)) {
      if (k === "status" || k === "panel" || k === "symbol" || k === "category") continue;
      data[k] = v;
    }
    // "ok" with no payload → treat as no-data (never fabricate).
    if (Object.keys(data).length === 0) return { mode: "coming_soon", symbol, category: "", data: {} };
    return { mode: "ok", symbol, category, data };
  }
  if (r.status === "locked") {
    // Any stray numeric on a locked response is DROPPED (B-CMP-3 defense-in-depth).
    return { mode: "locked", symbol, category, data: {} };
  }
  return { mode: "coming_soon", symbol, category: "", data: {} };
}

// Human labels for the scalar payload keys (descriptive, B-AI-1).
const VALUE_LABEL: Record<string, string> = {
  vix: "India VIX",
  pcr: "Put/Call ratio",
  gex_total: "Gamma exposure (total)",
  max_pain: "Max pain",
  spot_price: "Spot",
  divergence_points: "Divergence (points)",
};

function fmt(value: unknown): string {
  if (typeof value === "number") {
    return Number.isInteger(value) ? value.toLocaleString("en-IN") : value.toFixed(2);
  }
  return String(value);
}

/** Render one scalar indicator panel (VIX / PCR / GEX / max-pain). */
export function IndicatorPanel({
  title,
  panel,
  note,
}: {
  title: string;
  panel: GatedPanel;
  note?: string;
}) {
  if (panel.mode === "locked") {
    return (
      <LockedPanel
        category={panel.category || title}
        symbol={panel.symbol || undefined}
        note={note ?? "This indicator is available on a paid plan."}
      />
    );
  }
  if (panel.mode === "coming_soon") {
    return <ComingSoon title={title} symbol={panel.symbol || undefined} />;
  }

  const entries = Object.entries(panel.data).filter(
    ([, v]) => typeof v === "number" || typeof v === "string",
  );
  return (
    <div className="op-card" role="group" aria-label={`${title} ${panel.symbol}`.trim()}>
      <p
        style={{
          margin: 0,
          fontSize: 12,
          fontWeight: 600,
          letterSpacing: "0.08em",
          textTransform: "uppercase",
          color: "var(--op-faint)",
        }}
      >
        {title}
        {panel.symbol ? ` · ${panel.symbol}` : ""}
      </p>
      <dl style={{ margin: "12px 0 0" }}>
        {entries.map(([k, v]) => (
          <div
            key={k}
            style={{
              display: "flex",
              justifyContent: "space-between",
              gap: 12,
              padding: "4px 0",
            }}
          >
            <dt style={{ fontSize: 14, color: "var(--op-muted)" }}>
              {VALUE_LABEL[k] ?? k}
            </dt>
            <dd
              style={{
                margin: 0,
                fontSize: 20,
                fontWeight: 700,
                fontVariantNumeric: "tabular-nums",
                color: "var(--op-accent)",
              }}
            >
              {fmt(v)}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
