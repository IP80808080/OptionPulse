"""
IngestConfig — ingestion service settings loaded from environment.

All values have safe defaults so the service runs in dev without any setup.
The aiokafka producer falls back to dry-run mode when REDPANDA_BROKERS points
at an unreachable broker, so the ingestion loop can be exercised locally without
a running Redpanda instance.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class IngestConfig:
    brokers: str             # Redpanda/Kafka bootstrap servers
    raw_topic: str           # topic for options RawEvents
    darkpool_topic: str      # topic for dark pool prints
    watchlist: list[str]     # tickers to poll
    poll_interval: int       # seconds between option chain polls
    min_premium_usd: float   # minimum notional (mid × contracts × 100) to emit

    @classmethod
    def from_env(cls) -> "IngestConfig":
        watchlist_raw = os.environ.get("WATCHLIST", "SPY,QQQ,AAPL,MSFT,NVDA")
        return cls(
            brokers=os.environ.get("REDPANDA_BROKERS", "localhost:9092"),
            raw_topic=os.environ.get("INGEST_RAW_TOPIC", "flow.raw"),
            darkpool_topic=os.environ.get("INGEST_DARKPOOL_TOPIC", "flow.darkpool"),
            watchlist=[t.strip().upper() for t in watchlist_raw.split(",") if t.strip()],
            poll_interval=int(os.environ.get("INGEST_POLL_INTERVAL", "60")),
            min_premium_usd=float(os.environ.get("INGEST_MIN_PREMIUM_USD", "50000")),
        )
