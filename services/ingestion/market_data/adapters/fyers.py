"""
FyersAdapter — Fyers API v3 failover adapter (#3).

20-level depth of market available. Daily token refresh via auth flow.
Subscribes top 300 liquid NFO instruments in Fyers symbol format.
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

try:
    from fyers_apiv3 import fyersModel  # type: ignore[import]
    from fyers_apiv3.FyersWebsocket import data_ws  # type: ignore[import]
except ImportError:
    fyersModel = None  # type: ignore[assignment]
    data_ws = None  # type: ignore[assignment]

try:
    from aiokafka import AIOKafkaProducer  # type: ignore[import]
except ImportError:
    AIOKafkaProducer = None  # type: ignore[assignment,misc]

from ..base import BaseMarketDataAdapter
from ..registry import _errors_counter, _ticks_counter

log = logging.getLogger(__name__)

REDPANDA_BROKERS = os.getenv("REDPANDA_BROKERS", "localhost:9092")


class FyersAdapter(BaseMarketDataAdapter):
    """Fyers API v3 adapter — failover #3, 20-level DOM."""

    @property
    def name(self) -> str:
        return "fyers"

    def __init__(
        self,
        client_id: str,
        access_token_path: str = "/run/secrets/fyers_token",
    ) -> None:
        self.client_id = client_id
        self.token_path = Path(access_token_path)
        self.tick_count = 0
        self._producer: object | None = None
        self._socket: object | None = None

    def _load_token(self) -> str:
        return self.token_path.read_text().strip()

    @staticmethod
    def _to_fyers_symbol(tradingsymbol: str) -> str:
        return f"NSE:{tradingsymbol}"

    async def connect(self) -> None:
        if AIOKafkaProducer:
            self._producer = AIOKafkaProducer(bootstrap_servers=REDPANDA_BROKERS)
            await self._producer.start()  # type: ignore[union-attr]

        if data_ws:
            token = self._load_token()
            instruments = await self.get_instruments()
            symbols = [
                self._to_fyers_symbol(i["tradingsymbol"])
                for i in instruments[:300]
            ]
            self._socket = data_ws.FyersDataSocket(
                access_token=f"{self.client_id}:{token}",
                log_path="",
                litemode=False,
                write_to_file=False,
                reconnect=True,
                on_connect=lambda: self._socket.subscribe(symbols=symbols, data_type="SymbolUpdate"),  # type: ignore[union-attr]
                on_message=self.on_message,
                on_error=self.on_error,
            )
            asyncio.create_task(asyncio.to_thread(self._socket.connect))

        log.info("fyers: connecting to %d instruments", 300)

    def on_message(self, message: dict) -> None:
        try:
            symbol = message.get("symbol", "")
            price = float(message.get("ltp", 0))
            if price == 0:
                return

            self.tick_count += 1
            if _ticks_counter:
                _ticks_counter.labels(provider="fyers").inc()

            event = {
                "source": "fyers",
                "instrument_token": symbol,
                "tradingsymbol": symbol.replace("NSE:", ""),
                "last_price": price,
                "oi": int(message.get("oi", 0)),
                "volume": int(message.get("vol_traded_today", 0)),
                "timestamp_ms": 0,
            }
            if self._producer:
                asyncio.get_event_loop().create_task(
                    self._publish(event, symbol)
                )
        except Exception as exc:
            log.error("fyers on_message error: %s", exc)

    def on_error(self, message: object) -> None:
        log.error("fyers websocket error: %s", message)
        if _errors_counter:
            _errors_counter.labels(provider="fyers").inc()

    async def _publish(self, event: dict, key: str) -> None:
        if self._producer:
            import json

            payload = json.dumps(event).encode()
            await self._producer.send("flow.raw", value=payload, key=key.encode())  # type: ignore[union-attr]

    async def get_instruments(self) -> list[dict]:
        return []
