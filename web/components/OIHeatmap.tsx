/**
 * OI heatmap — FE1.6. Renders open-interest-by-strike from the `/api/v1/dashboard/oi/*`
 * payload as an accessible table with a per-row intensity cue (a descriptive shade of the
 * red accent scaled to OI; never a directional colour). Server-rendered. Locked/coming-soon
 * fall back via the shared gate. Descriptive copy only (B-AI-1).
 */
import { ComingSoon } from "./ComingSoon";
import type { GatedPanel } from "./IndicatorPanel";
import { LockedPanel } from "./LockedPanel";

interface Strike {
  strike: number;
  option_type: string;
  oi: number;
  oi_delta: number;
}

const CATEGORY = "Open interest heatmap";

export function OIHeatmap({ panel }: { panel: GatedPanel }) {
  if (panel.mode === "locked") {
    return (
      <LockedPanel
        category={panel.category || CATEGORY}
        symbol={panel.symbol || undefined}
        note="The open-interest heatmap is available on a paid plan."
      />
    );
  }
  if (panel.mode === "coming_soon") {
    return <ComingSoon title={CATEGORY} symbol={panel.symbol || undefined} />;
  }

  const strikes = (
    Array.isArray(panel.data.strikes) ? panel.data.strikes : []
  ) as Strike[];
  if (strikes.length === 0) {
    return <ComingSoon title={CATEGORY} symbol={panel.symbol || undefined} />;
  }
  const maxOi = Math.max(...strikes.map((s) => s.oi || 0), 1);

  return (
    <div className="op-table-wrap">
      <table className="op-table">
        <caption className="op-sr-only">
          {CATEGORY} for {panel.symbol}: open interest and change by strike
        </caption>
        <thead>
          <tr>
            <th scope="col">Strike</th>
            <th scope="col">Type</th>
            <th scope="col">Open interest</th>
            <th scope="col">Change</th>
          </tr>
        </thead>
        <tbody>
          {strikes.map((s, i) => {
            const intensity = Math.min((s.oi || 0) / maxOi, 1);
            return (
              <tr key={`${s.strike}-${s.option_type}-${i}`}>
                <th scope="row">{s.strike}</th>
                <td>{s.option_type}</td>
                <td
                  style={{
                    background: `rgba(228, 0, 43, ${(intensity * 0.18).toFixed(3)})`,
                    fontVariantNumeric: "tabular-nums",
                  }}
                >
                  {(s.oi ?? 0).toLocaleString("en-IN")}
                </td>
                <td style={{ fontVariantNumeric: "tabular-nums", color: "var(--op-muted)" }}>
                  {(s.oi_delta ?? 0).toLocaleString("en-IN")}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
