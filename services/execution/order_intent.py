"""OrderIntent value object — founder-only (Tier 0) hypothetical trade intent.

SCAFFOLD: constructor is a stub. /flow next builds the real logic (G1).

Compliance contract (do not relax when implementing):
- Descriptive-only: NO advice/directive text (B-AI-1). An OrderIntent records a
  hypothetical intent derived from a fired signal; it carries NO recommendation,
  prediction, or "should/buy/bullish" language. No free-text advice field.
- Tier-0 founder-only: construction and any hand-off path must be gated by
  services/api/auth/tier_guard and refuse non-founder callers (fail-closed).
- `mode` defaults to 'paper'. The only permissible modes are 'paper' | 'handoff'
  (manual-confirm). 'live'/'auto' are unrepresentable — NO auto-execution
  (B-CMP-1 hard refuse on any real place_order).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OrderIntent:
    """A hypothetical, founder-only order intent derived from a fired signal.

    Fields:
        symbol:          instrument symbol (e.g. "BANKNIFTY").
        strike:          option strike price.
        expiry:          contract expiry (date / ISO string).
        side:            "BUY" or "SELL" (descriptive of the hypothetical leg).
        qty:             quantity in lots.
        source_signal_id: id of the signal that produced this intent (provenance).
        mode:            'paper' (default) or 'handoff'; never 'live'/'auto'.
    """

    symbol: str
    strike: float
    expiry: str
    side: str
    qty: int
    source_signal_id: str
    mode: str = "paper"

    def __post_init__(self) -> None:
        # TODO: implement
        # - founder-only gate (refuse non-founder callers; fail-closed)
        # - validate mode in {"paper", "handoff"} (reject 'live'/'auto')
        # - validate side in {"BUY", "SELL"}
        # - assert NO advice/directive text on any field (B-AI-1)
        raise NotImplementedError("scaffold: OrderIntent — built by /flow next (G1)")
