"""Founder-only (Tier 0) paper execution scaffold — hypothetical fills only.

SCAFFOLD: no real logic yet. /flow next builds G1.

Hard constraints (do not relax when implementing):
- Descriptive-only, NO advice/directive text anywhere in this package (B-AI-1).
- Tier-0 founder-only; every order-intent path must refuse non-founder callers.
- `paper` is the default and only auto mode; there is NO auto-execution.
- Extends services/backtest — this is a forward, hypothetical sim ledger, never
  a real order path. Auto `place_order` is a HARD REFUSE (B-CMP-1).
"""

# TODO: implement — export OrderIntent and PaperBook once G1 is built.
__all__: list[str] = []
