/**
 * Indicators dashboard route (Server Component) — FE1.6. VIX / PCR / GEX / max-pain panels
 * over the FE1.2 read endpoints. Tier is resolved server-side; for a non-entitled tier the
 * panels are rendered LOCKED WITHOUT fetching, so no restricted numeric can enter the
 * response or DOM (B-CMP-3). Entitled tiers fetch each panel and render its measured values
 * or a "coming soon" shell where no data exists (B-AI-3). No client JS on this surface.
 */
import "@/app/globals.css";

import { bffFetch } from "@/lib/api";
import { getSession } from "@/lib/session";
import {
  gatePanel,
  IndicatorPanel,
  isPanelEntitled,
  lockedPanel,
  type GatedPanel,
} from "@/components/IndicatorPanel";

export const dynamic = "force-dynamic";

const SYMBOL = "NIFTY";

interface IndicatorSpec {
  title: string;
  symbol: string;
  path: string;
}
const INDICATORS: IndicatorSpec[] = [
  { title: "India VIX", symbol: "INDIA_VIX", path: "/api/v1/dashboard/vix" },
  { title: "Put/Call ratio", symbol: SYMBOL, path: `/api/v1/dashboard/pcr/${SYMBOL}` },
  { title: "Gamma exposure", symbol: SYMBOL, path: `/api/v1/dashboard/gex/${SYMBOL}` },
  { title: "Max pain", symbol: SYMBOL, path: `/api/v1/dashboard/max-pain/${SYMBOL}` },
];

async function fetchPanel(path: string): Promise<unknown> {
  try {
    const res = await bffFetch(path);
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

export default async function IndicatorsPage() {
  const { tier } = await getSession();
  const entitled = isPanelEntitled(tier);

  const panels: GatedPanel[] = entitled
    ? (await Promise.all(INDICATORS.map((i) => fetchPanel(i.path)))).map(gatePanel)
    : INDICATORS.map((i) => lockedPanel(i.symbol, i.title));

  return (
    <main className="op-page">
      <p className="op-kicker">Positioning & volatility</p>
      <h1 className="op-h1">Indicators</h1>
      <section className="op-grid" aria-label="Market indicators">
        {INDICATORS.map((spec, i) => (
          <IndicatorPanel key={spec.title} title={spec.title} panel={panels[i]} />
        ))}
      </section>
    </main>
  );
}
