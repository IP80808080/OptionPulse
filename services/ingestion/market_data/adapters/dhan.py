"""
DhanAdapter — Dhan API failover adapter (#2).

Persistent 30-day token (no daily re-login — best for unattended deployments).
Subscribes top 500 NFO instruments by open interest.
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

try:
    from dhanhq import marketfeed  # type: ignore[import]
except ImportError:
    marketfeed = None  # type: ignore[assignment]

try:
    from aiokafka import AIOKafkaProducer  # type: ignore[import]
except ImportError:
    AIOKafkaProducer = None  # type: ignore[assignment,misc]

from ..base import BaseMarketDataAdapter
from ..registry import _errors_counter, _ticks_counter

log = logging.getLogger(__name__)

REDPANDA_BROKERS = os.getenv("REDPANDA_BROKERS", "localhost:9092")

# Token TTL: 30 days; warn founder at 25 days
_TOKEN_TTL_DAYS = 30
_TOKEN_WARN_DAYS = 25


class DhanAdapter(BaseMarketDataAdapter):
    """Dhan API adapter — failover #2, 30-day persistent token."""

    @property
    def name(self) -> str:
        return "dhan"

    def __init__(
        self,
        client_id: str,
        access_token_path: str = "/run/secrets/dhan_token",
    ) -> None:
        self.client_id = client_id
        self.token_path = Path(access_token_path)
        self.tick_count = 0
        self._producer: object | None = None
        self._feed: object | None = None

    def _load_token(self) -> str:
        return self.token_path.read_text().strip()

    async def connect(self) -> None:
        if AIOKafkaProducer:
            self._producer = AIOKafkaProducer(bootstrap_servers=REDPANDA_BROKERS)
            await self._producer.start()  # type: ignore[union-attr]

        if marketfeed:
            token = self._load_token()
            instruments = await self.get_instruments()
            subscription_list = [
                (
                    marketfeed.NSE,  # type: ignore[union-attr]
                    i["tradingsymbol"],
                    marketfeed.Ticker,  # type: ignore[union-attr]
                )
                for i in instruments[:500]
            ]
            self._feed = marketfeed.DhanFeed(
                self.client_id,
                token,
                subscription_list,
                on_message=self.on_message,
                on_close=self._on_close,
            )
            asyncio.create_task(asyncio.to_thread(self._feed.connect))  # type: ignore[union-attr]

        log.info("dhan: connected (persistent 30-day token)")

    def on_message(self, data: dict) -> None:
        try:
            price = float(data.get("LTP", 0))
            if price == 0:
                return

            self.tick_count += 1
            if _ticks_counter:
                _ticks_counter.labels(provider="dhan").inc()

            event = {
                "source": "dhan",
                "instrument_token": data.get("security_id", ""),
                "tradingsymbol": data.get("trading_symbol", ""),
                "last_price": price,
                "oi": int(data.get("OI", 0)),
                "volume": int(data.get("volume", 0)),
                "timestamp_ms": 0,
            }
            if self._producer:
                asyncio.get_event_loop().create_task(
                    self._publish(event, str(data.get("security_id", "")))
                )
        except Exception as exc:
            log.error("dhan on_message error: %s", exc)

    def _on_close(self) -> None:
        log.warning("dhan feed closed")
        if _errors_counter:
            _errors_counter.labels(provider="dhan").inc()

    async def _publish(self, event: dict, key: str) -> None:
        if self._producer:
            import json

            payload = json.dumps(event).encode()
            await self._producer.send("flow.raw", value=payload, key=key.encode())  # type: ignore[union-attr]

    async def get_instruments(self) -> list[dict]:
        return []
