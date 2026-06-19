"""
broker_targets — per-broker manual-confirm hand-off ticket builders.

OptionPulse NEVER submits an order. Each target module below builds a *pre-fill*
payload only (a broker ticket the founder reviews and confirms by hand inside the
broker's own app). There is no `place_order` here and there must never be one
(B-CMP-1, manual-confirm only). Tier-0 founder-only; no subscriber path exists.

No predictive/advice copy lives in any ticket (B-AI-1) — tickets carry mechanical
order parameters (symbol, side, qty, price-type) only, never narrative.

The REGISTRY maps a broker key -> its `make_ticket(intent)` callable so the
hand-off layer can fail over across ALL 7 brokers (never hardcoded to Kite). This
mirrors the read-only data-adapter set in services/ingestion/market_data/adapters/
and deliberately avoids single-vendor lock-in.

# TODO: implement
"""

from __future__ import annotations

from typing import Any, Callable, Dict

from . import alice, angel, dhan, fyers, kite, shoonya, upstox

# broker key -> make_ticket(intent) callable. All 7 brokers; no single-vendor lock-in.
# Order here is registration only — live-session selection / failover is decided in
# services.execution.broker_handoff.build_handoff, not by this dict's order.
REGISTRY: Dict[str, Callable[[Any], Dict[str, Any]]] = {
    "kite": kite.make_ticket,
    "dhan": dhan.make_ticket,
    "fyers": fyers.make_ticket,
    "angel": angel.make_ticket,
    "shoonya": shoonya.make_ticket,
    "alice": alice.make_ticket,
    "upstox": upstox.make_ticket,
}

# Canonical broker keys, in registry order. Failover iterates this set, never a
# Kite-only constant.
BROKER_KEYS = tuple(REGISTRY.keys())

__all__ = ["REGISTRY", "BROKER_KEYS"]
