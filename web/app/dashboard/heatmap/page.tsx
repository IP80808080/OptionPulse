/**
 * OI heatmap dashboard route (Server Component) — FE1.6. Open interest by strike over the
 * FE1.2 `/api/v1/dashboard/oi/{symbol}` endpoint. A non-entitled tier renders LOCKED without
 * fetching (B-CMP-3); an entitled tier renders the heatmap or a "coming soon" shell. No
 * client JS.
 */
import "@/app/globals.css";

import { bffFetch } from "@/lib/api";
import { getSession } from "@/lib/session";
import { gatePanel, isPanelEntitled, lockedPanel } from "@/components/IndicatorPanel";
import { OIHeatmap } from "@/components/OIHeatmap";

export const dynamic = "force-dynamic";

const SYMBOL = "NIFTY";

export default async function HeatmapPage() {
  const { tier } = await getSession();

  let panel = lockedPanel(SYMBOL, "Open interest heatmap");
  if (isPanelEntitled(tier)) {
    try {
      const res = await bffFetch(`/api/v1/dashboard/oi/${SYMBOL}`);
      panel = gatePanel(res.ok ? await res.json() : null);
    } catch {
      panel = gatePanel(null); // → coming_soon shell, never a fabricated value
    }
  }

  return (
    <main className="op-page">
      <p className="op-kicker">Open interest</p>
      <h1 className="op-h1">OI heatmap · {SYMBOL}</h1>
      <OIHeatmap panel={panel} />
    </main>
  );
}
