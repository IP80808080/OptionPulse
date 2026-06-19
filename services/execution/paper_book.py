"""PaperBook — hypothetical paper-fill ledger and running sim P&L (Tier 0).

SCAFFOLD: methods are stubs. /flow next builds the real logic (G1).

Compliance contract (do not relax when implementing):
- HYPOTHETICAL ONLY: records simulated fills and a running simulation P&L.
  ZERO real orders are ever placed — no broker order API is called from here
  (B-CMP-1 hard refuse on auto place_order).
- Extends services/backtest: this is a forward, append-only sim ledger of the
  same shape as the historical backtest, not a live trading path.
- Founder-only (Tier 0). Running P&L is recomputed/aggregated at read time;
  fills are immutable, append-only rows (B-CMP-2 forward-correct discipline).
- Descriptive-only: no advice/directive output (B-AI-1).
"""

from __future__ import annotations

from .order_intent import OrderIntent


class PaperBook:
    """A founder-only ledger of hypothetical fills with running simulated P&L."""

    def record_fill(self, intent: OrderIntent, sim_fill_price: float) -> None:
        """Append an immutable hypothetical fill for `intent` at a sim price.

        No real order is placed. Persists to flow.paper_trade_book (append-only).
        """
        # TODO: implement
        raise NotImplementedError("scaffold: PaperBook.record_fill — built by /flow next (G1)")

    def running_pnl(self) -> float:
        """Return the running simulated P&L, aggregated at read time.

        Hypothetical only; never mutates stored fills.
        """
        # TODO: implement
        raise NotImplementedError("scaffold: PaperBook.running_pnl — built by /flow next (G1)")
