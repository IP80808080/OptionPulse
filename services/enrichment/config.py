"""
EnrichConfig — enrichment service settings loaded from environment.

All values have safe defaults so the service runs in dev without any setup.
The consumer falls back to dry-run mode when aiokafka is not installed or
Redpanda is unreachable.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class EnrichConfig:
    brokers: str              # Redpanda/Kafka bootstrap servers
    events_topic: str         # source: classified FlowEvents from classifier
    enriched_topic: str       # sink: enriched events ready for narrative (S2.2)
    watchlist: list[str]      # tickers to pre-warm the IV cache for at startup
    iv_cache_ttl: int         # seconds to cache per-ticker IV percentile
    earnings_refresh_hours: int  # how often to re-fetch the earnings calendar
    form4_refresh_hours: int  # how often to reset the rolling Form4 window

    @classmethod
    def from_env(cls) -> "EnrichConfig":
        watchlist_raw = os.environ.get("WATCHLIST", "SPY,QQQ,AAPL,MSFT,NVDA")
        return cls(
            brokers=os.environ.get("REDPANDA_BROKERS", "localhost:9092"),
            events_topic=os.environ.get("EVENTS_TOPIC", "flow.events"),
            enriched_topic=os.environ.get("ENRICHED_TOPIC", "flow.enriched"),
            watchlist=[t.strip().upper() for t in watchlist_raw.split(",") if t.strip()],
            iv_cache_ttl=int(os.environ.get("IV_CACHE_TTL", "900")),
            earnings_refresh_hours=int(os.environ.get("EARNINGS_REFRESH_HOURS", "24")),
            form4_refresh_hours=int(os.environ.get("FORM4_REFRESH_HOURS", "4")),
        )
