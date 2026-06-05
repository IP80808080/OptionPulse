"""
UpstoxAdapter — Upstox API v2 failover adapter (#1).

Max 200 instruments per WebSocket connection (Upstox hard limit).
Subscribes only to the top-200 liquid NFO instruments.
"""

from __future__ import annotations

import asyncio
import logging
import os

try:
    import upstox_client  # type: ignore[import]
except ImportError:
    upstox_client = None  # type: ignore[assignment]

try:
    from aiokafka import AIOKafkaProducer  # type: ignore[import]
except ImportError:
    AIOKafkaProducer = None  # type: ignore[assignment,misc]

from pathlib import Path

from ..base import BaseMarketDataAdapter
from ..registry import _errors_counter, _ticks_counter

log = logging.getLogger(__name__)

REDPANDA_BROKERS = os.getenv("REDPANDA_BROKERS", "localhost:9092")

UPSTOX_API_URL = "https://api.upstox.com/v2"


class UpstoxAdapter(BaseMarketDataAdapter):
    """Upstox API v2 adapter — failover #1, up to 200 NFO instruments."""

    @property
    def name(self) -> str:
        return "upstox"

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        access_token_path: str = "/run/secrets/upstox_token",
    ) -> None:
        self.api_key = api_key
        self.api_secret = api_secret
        self.token_path = Path(access_token_path)
        self.tick_count = 0
        self._producer: object | None = None
        self._streamer: object | None = None

    def _load_access_token(self) -> str:
        return self.token_path.read_text().strip()

    async def connect(self) -> None:
        if AIOKafkaProducer:
            self._producer = AIOKafkaProducer(bootstrap_servers=REDPANDA_BROKERS)
            await self._producer.start()  # type: ignore[union-attr]

        instruments = await self.get_instruments(limit=200)
        instrument_keys = [i["tradingsymbol"] for i in instruments]

        if upstox_client:
            access_token = self._load_access_token()
            configuration = upstox_client.Configuration()
            configuration.access_token = access_token

            self._streamer = upstox_client.MarketDataStreamer(
                upstox_client.ApiClient(configuration)
            )
            self._streamer.on_message = self.on_message
            self._streamer.on_error = self.on_error
            asyncio.create_task(
                asyncio.to_thread(self._streamer.connect, instrument_keys)
            )

        log.info("upstox: connected, subscribing %d instruments", len(instrument_keys))

    def on_message(self, data: object) -> None:
        try:
            feed = data.feeds  # type: ignore[union-attr]
            for symbol, feed_data in (feed or {}).items():
                ltpc = getattr(feed_data, "ltpc", None)
                if not ltpc:
                    continue
                price = float(getattr(ltpc, "ltp", 0))
                if price == 0:
                    continue

                self.tick_count += 1
                if _ticks_counter:
                    _ticks_counter.labels(provider="upstox").inc()

                event = {
                    "source": "upstox",
                    "instrument_token": symbol,
                    "tradingsymbol": symbol,
                    "last_price": price,
                    "oi": int(getattr(feed_data, "oi", 0) or 0),
                    "volume": int(getattr(feed_data, "volume", 0) or 0),
                    "timestamp_ms": 0,
                }
                if self._producer:
                    asyncio.get_event_loop().create_task(
                        self._publish(event, symbol)
                    )
        except Exception as exc:
            log.error("upstox on_message error: %s", exc)

    def on_error(self, ws: object, error: object) -> None:
        log.error("upstox websocket error: %s", error)
        if _errors_counter:
            _errors_counter.labels(provider="upstox").inc()

    async def _publish(self, event: dict, key: str) -> None:
        if self._producer:
            import json

            payload = json.dumps(event).encode()
            await self._producer.send("flow.raw", value=payload, key=key.encode())  # type: ignore[union-attr]

    async def get_instruments(self, limit: int = 200) -> list[dict]:
        try:
            import aiohttp

            token = self._load_access_token()
            headers = {"Authorization": f"Bearer {token}"}
            async with aiohttp.ClientSession() as session:
                url = f"{UPSTOX_API_URL}/market-quote/instruments"
                async with session.get(
                    url, headers=headers, params={"segment": "NSE_FO"}
                ) as resp:
                    raw = await resp.json()
            instruments = sorted(
                raw.get("data", []),
                key=lambda x: x.get("oi", 0),
                reverse=True,
            )[:limit]
            return [
                {
                    "instrument_token": i.get("instrument_key", ""),
                    "tradingsymbol": i.get("trading_symbol", ""),
                    "exchange": "NSE",
                    "expiry": str(i.get("expiry", "")),
                    "strike": float(i.get("strike_price", 0)),
                    "lot_size": int(i.get("lot_size", 1)),
                    "segment": "NFO",
                }
                for i in instruments
            ]
        except Exception as exc:
            log.error("upstox get_instruments failed: %s", exc)
            return []
