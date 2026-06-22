"""
broker_handoff — manual-confirm broker hand-off builder (Tier-0 founder-only).

OptionPulse NEVER submits an order. This module selects a LIVE broker session and
builds a *manual-confirm hand-off object* that pre-fills the broker ticket. The
founder reviews and confirms the order by hand INSIDE the broker's own app — this
code path neither places nor transmits any order (B-CMP-1, manual-confirm only).
There is intentionally no `place_order`/`submit` here and there must never be one.

Tier-0 founder-only: there is no subscriber path. Subscribers (Tier 1 / Tier 2)
have no access to hand-off; the calling layer must gate this to FOUNDER via
services.api.auth.tier_guard before invocation.

Broker selection fails over across ALL 7 brokers (Kite, Dhan, Fyers, Angel One,
Shoonya, Alice Blue, Upstox) using services.execution.broker_targets.REGISTRY —
it is NEVER hardcoded to Kite. The first broker with a verified LIVE session wins;
if it is unavailable, the next is tried.

The hand-off object carries mechanical order parameters only (symbol, side, qty,
price-type, the selected broker, and a deep-link/pre-fill payload). It carries NO
predictive/advice copy (B-AI-1) — no narrative, no rationale, no target/stop.

# TODO: implement
"""

from __future__ import annotations

from typing import Any, Dict

# Imported for the G2 hand-off implementation (`_select_live_broker` iterates
# BROKER_KEYS and dispatches via REGISTRY — see the module + function docstrings).
# Kept wired now so the contract is explicit; consumed when G2 fills the bodies.
from .broker_targets import BROKER_KEYS, REGISTRY  # noqa: F401


def _select_live_broker(intent: Any) -> str:
    """Return the key of the first broker with a verified LIVE session.

    Iterates BROKER_KEYS (all 7) and probes each broker's live session, failing
    over in order. NEVER hardcoded to Kite. Raises if no live session exists.

    # TODO: implement (probe live sessions; failover across all 7 brokers)
    """
    raise NotImplementedError("live-broker selection / failover not implemented")


def build_handoff(intent: Any) -> Dict[str, Any]:
    """Build a manual-confirm hand-off object that pre-fills a broker ticket.

    Selects a live broker (failover across all 7; never Kite-only), then delegates
    to that broker's REGISTRY target `make_ticket(intent)` to produce the pre-fill
    payload. Returns the hand-off object for the founder to confirm by hand in the
    broker app. NEVER submits an order (B-CMP-1). NO advice/predictive copy (B-AI-1).
    Tier-0 founder-only; no subscriber path.

    # TODO: implement (assemble manual-confirm hand-off; no order submission)
    """
    raise NotImplementedError("build_handoff not implemented")
