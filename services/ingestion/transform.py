"""
Transform market data models into JSON-serializable RawEvent and dark pool
event dicts that match the proto/flow.proto schema.

JSON is used here rather than proto-generated code so the pipeline can be
built and tested before protoc codegen is wired into the build.  The
classifier (S1.3, Rust) deserializes these same JSON shapes.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from .market_data.models import DarkPoolPrint, OptionChain, OptionQuote


def option_quote_to_raw_event(
    quote: OptionQuote,
    chain: OptionChain,
    new_contracts: int,
    *,
    is_simulated: bool,
) -> dict:
    """Build one RawEvent dict from a volume-delta detected on an option quote."""
    mid = (quote.bid + quote.ask) / 2.0
    return {
        "id": str(uuid.uuid4()),
        "ts": datetime.now(timezone.utc).isoformat(),
        "underlying": chain.underlying,
        "expiry": quote.expiry.isoformat(),
        "strike": quote.strike,
        "right": quote.right.value,       # "call" | "put"
        "contracts": new_contracts,
        "premium_usd": round(mid * new_contracts * 100.0, 2),
        "bid": quote.bid,
        "ask": quote.ask,
        "exchange": "unknown",
        "condition": "SNAPSHOT",          # chain-derived, not a live OPRA tick
        "is_simulated": is_simulated,
    }


def darkpool_print_to_event(print_: DarkPoolPrint) -> dict:
    """Build a dark pool event dict from a DarkPoolPrint."""
    return {
        "id": str(uuid.uuid4()),
        "ts": print_.ts.isoformat(),
        "underlying": print_.underlying,
        "price": print_.price,
        "size": print_.size,
        "venue": print_.venue,
        "is_simulated": print_.is_simulated,
    }


def chain_to_raw_events(
    chain: OptionChain,
    prev_volume: dict[str, int],
    *,
    min_premium_usd: float = 50_000.0,
    seed_only: bool = False,
) -> list[dict]:
    """
    Diff a chain snapshot against prev_volume to find new option activity.

    On the first poll (seed_only=True) the cache is not yet populated so
    we'd emit the entire day's cumulative volume as new events — instead we
    return nothing and let the caller populate prev_volume as a baseline.
    Subsequent polls emit only the incremental volume delta.

    A quote is included when:
      - volume delta > 0
      - mid-market premium on that delta >= min_premium_usd
    """
    if seed_only:
        return []

    events: list[dict] = []
    for quote in chain.quotes:
        if quote.bid <= 0 and quote.ask <= 0:
            continue

        key = f"{chain.underlying}:{quote.expiry}:{quote.strike}:{quote.right.value}"
        prev = prev_volume.get(key, 0)
        new_contracts = max(0, quote.volume - prev)
        if new_contracts <= 0:
            continue

        mid = (quote.bid + quote.ask) / 2.0
        if mid * new_contracts * 100.0 < min_premium_usd:
            continue

        events.append(
            option_quote_to_raw_event(
                quote,
                chain,
                new_contracts,
                is_simulated=False,   # Polygon free = real delayed data, not simulation
            )
        )

    return events
