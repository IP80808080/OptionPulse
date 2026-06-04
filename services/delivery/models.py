"""
AlertFilter — user-configured filter criteria.
AlertMatch — a filter that matched an incoming EnrichedEvent.

Filters are currently loaded from env-var config (DELIVERY_FILTERS_JSON).
Full per-user persistence lands in S3.2 (Stripe + subscriber gating).
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field


@dataclass
class AlertFilter:
    filter_id: str
    label: str                        # display name, e.g. "AAPL sweeps"

    # ── Criteria (all conditions AND-ed; empty set = pass-all) ─────────────────
    tickers: frozenset[str] = field(default_factory=frozenset)  # empty = all
    classifications: frozenset[str] = field(default_factory=frozenset)  # sweep/block/single
    sides: frozenset[str] = field(default_factory=frozenset)    # bid/ask/mid
    min_premium_usd: float = 0.0
    zero_dte_only: bool = False

    # ── Delivery targets ───────────────────────────────────────────────────────
    discord_webhook_url: str = ""
    telegram_chat_id: str = ""

    @classmethod
    def from_dict(cls, d: dict) -> "AlertFilter":
        return cls(
            filter_id=d["filter_id"],
            label=d.get("label", d["filter_id"]),
            tickers=frozenset(t.upper() for t in d.get("tickers", [])),
            classifications=frozenset(d.get("classifications", [])),
            sides=frozenset(d.get("sides", [])),
            min_premium_usd=float(d.get("min_premium_usd", 0.0)),
            zero_dte_only=bool(d.get("zero_dte_only", False)),
            discord_webhook_url=d.get("discord_webhook_url", ""),
            telegram_chat_id=d.get("telegram_chat_id", ""),
        )

    def to_dict(self) -> dict:
        d = dataclasses.asdict(self)
        d["tickers"] = sorted(self.tickers)
        d["classifications"] = sorted(self.classifications)
        d["sides"] = sorted(self.sides)
        return d


@dataclass
class AlertMatch:
    filter_id: str
    label: str
    event: dict
