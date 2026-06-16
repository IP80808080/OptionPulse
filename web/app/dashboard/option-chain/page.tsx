/**
 * Option-chain dashboard route (Server Component) — FE1.6. The option chain over the FE1.2
 * `/api/v1/dashboard/option-chain/{symbol}` endpoint. A non-entitled tier renders LOCKED
 * without fetching (B-CMP-3); an entitled tier renders the chain table or a "coming soon"
 * shell. No client JS.
 */
import "@/app/globals.css";

import { bffFetch } from "@/lib/api";
import { getSession } from "@/lib/session";
import { gatePanel, isPanelEntitled, lockedPanel } from "@/components/IndicatorPanel";
import { OptionChainTable } from "@/components/OptionChainTable";

export const dynamic = "force-dynamic";

const SYMBOL = "NIFTY";

export default async function OptionChainPage() {
  const { tier } = await getSession();

  let panel = lockedPanel(SYMBOL, "Option chain");
  if (isPanelEntitled(tier)) {
    try {
      const res = await bffFetch(`/api/v1/dashboard/option-chain/${SYMBOL}`);
      panel = gatePanel(res.ok ? await res.json() : null);
    } catch {
      panel = gatePanel(null);
    }
  }

  return (
    <main className="op-page">
      <p className="op-kicker">Derivatives</p>
      <h1 className="op-h1">Option chain · {SYMBOL}</h1>
      <OptionChainTable panel={panel} />
    </main>
  );
}
