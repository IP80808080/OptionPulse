/**
 * Option-chain table — FE1.6. Renders the `/api/v1/dashboard/option-chain/*` payload
 * (strike / type / OI / last price / IV) as an accessible, horizontally-scrollable table.
 * Server-rendered. Locked/coming-soon fall back via the shared gate. Values are stated as
 * measured numbers — descriptive only, no directional language (B-AI-1).
 */
import { ComingSoon } from "./ComingSoon";
import type { GatedPanel } from "./IndicatorPanel";
import { LockedPanel } from "./LockedPanel";

interface ChainRow {
  strike: number;
  option_type: string;
  oi: number;
  last_price: number;
  iv: number | null;
}

const CATEGORY = "Option chain";

export function OptionChainTable({ panel }: { panel: GatedPanel }) {
  if (panel.mode === "locked") {
    return (
      <LockedPanel
        category={panel.category || CATEGORY}
        symbol={panel.symbol || undefined}
        note="The option chain is available on a paid plan."
      />
    );
  }
  if (panel.mode === "coming_soon") {
    return <ComingSoon title={CATEGORY} symbol={panel.symbol || undefined} />;
  }

  const rows = (
    Array.isArray(panel.data.strikes) ? panel.data.strikes : []
  ) as ChainRow[];
  if (rows.length === 0) {
    return <ComingSoon title={CATEGORY} symbol={panel.symbol || undefined} />;
  }

  return (
    <div className="op-table-wrap">
      <table className="op-table">
        <caption className="op-sr-only">
          {CATEGORY} for {panel.symbol}: open interest, last price, and implied volatility by
          strike
        </caption>
        <thead>
          <tr>
            <th scope="col">Strike</th>
            <th scope="col">Type</th>
            <th scope="col">Open interest</th>
            <th scope="col">Last price</th>
            <th scope="col">IV</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={`${r.strike}-${r.option_type}-${i}`}>
              <th scope="row">{r.strike}</th>
              <td>{r.option_type}</td>
              <td style={{ fontVariantNumeric: "tabular-nums" }}>
                {(r.oi ?? 0).toLocaleString("en-IN")}
              </td>
              <td style={{ fontVariantNumeric: "tabular-nums" }}>
                {typeof r.last_price === "number" ? r.last_price.toFixed(2) : "—"}
              </td>
              <td style={{ fontVariantNumeric: "tabular-nums", color: "var(--op-muted)" }}>
                {typeof r.iv === "number" ? r.iv.toFixed(2) : "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
