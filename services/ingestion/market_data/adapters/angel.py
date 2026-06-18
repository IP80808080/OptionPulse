"""
AngelOneAdapter — Angel One SmartAPI failover adapter (#4).

TOTP-scriptable login. Subscription mode 3 (SNAP_QUOTE) includes OI data.
Supports MCX segment via SmartAPI.
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

try:
    import pyotp  # type: ignore[import]
except ImportError:
    pyotp = None  # type: ignore[assignment]

try:
    from SmartApi import SmartConnect  # type: ignore[import]
    from SmartApi.smartWebSocketV2 import SmartWebSocketV2  # type: ignore[import]
except ImportError:
    SmartConnect = None  # type: ignore[assignment,misc]
    SmartWebSocketV2 = None  # type: ignore[assignment,misc]

try:
    from aiokafka import AIOKafkaProducer  # type: ignore[import]
except ImportError:
    AIOKafkaProducer = None  # type: ignore[assignment,misc]

from ..base import BaseMarketDataAdapter
from ..registry import _errors_counter, _ticks_counter
from ..reload import consume_reauth

log = logging.getLogger(__name__)

REDPANDA_BROKERS = os.getenv("REDPANDA_BROKERS", "localhost:9092")

_SNAP_QUOTE_MODE = 3


class AngelOneAdapter(BaseMarketDataAdapter):
    """Angel One SmartAPI adapter — failover #4, TOTP-scriptable."""

    @property
    def name(self) -> str:
        return "angel"

    def __init__(
        self,
        api_key: str,
        client_id: str,
        mpin_path: str = "/run/secrets/angel_mpin",
        totp_secret_path: str = "/run/secrets/angel_totp",
    ) -> None:
        self.api_key = api_key
        self.client_id = client_id
        self.mpin_path = Path(mpin_path)
        self.totp_secret_path = Path(totp_secret_path)
        self.tick_count = 0
        self._producer: object | None = None
        self._ws: object | None = None
        self._auth_token: str | None = None
        self._feed_token: str | None = None

    def _generate_totp(self) -> str:
        secret = self.totp_secret_path.read_text().strip()
        if pyotp:
            return pyotp.TOTP(secret).now()
        return ""

    def _login(self) -> None:
        if not SmartConnect:
            return
        mpin = self.mpin_path.read_text().strip()
        totp = self._generate_totp()
        obj = SmartConnect(api_key=self.api_key)
        data = obj.generateSession(self.client_id, mpin, totp)
        self._auth_token = data["data"]["jwtToken"]
        self._feed_token = obj.getfeedToken()

    async def connect(self) -> None:
        if AIOKafkaProducer:
            self._producer = AIOKafkaProducer(bootstrap_servers=REDPANDA_BROKERS)
            await self._producer.start()  # type: ignore[union-attr]

        await asyncio.to_thread(self._login)

        if SmartWebSocketV2 and self._auth_token:
            instruments = await self.get_instruments()
            token_list = [
                {"exchangeType": 2, "tokens": [i["instrument_token"] for i in instruments[:500]]}
            ]
            self._ws = SmartWebSocketV2(
                self._auth_token,
                self.api_key,
                self.client_id,
                self._feed_token,
            )
            self._ws.on_data = self.on_data  # type: ignore[union-attr]
            self._ws.on_error = self.on_error  # type: ignore[union-attr]
            asyncio.create_task(
                asyncio.to_thread(
                    lambda: self._ws.connect(  # type: ignore[union-attr]
                        correlation_id="op_angel",
                        mode=_SNAP_QUOTE_MODE,
                        token_list=token_list,
                    )
                )
            )

        # Re-login in-memory when jugaad publishes a reauth signal (no token file).
        asyncio.create_task(
            consume_reauth("angel", self._reauth, brokers_servers=REDPANDA_BROKERS)
        )

        log.info("angel: SmartWebSocketV2 connecting (mode=SNAP_QUOTE)")

    async def _reauth(self) -> None:
        log.info("angel: reauth signal — re-running headless TOTP login")
        await asyncio.to_thread(self._login)

    def on_data(self, ws: object, message: dict) -> None:
        try:
            price = float(message.get("last_traded_price", 0)) / 100
            if price == 0:
                return

            self.tick_count += 1
            if _ticks_counter:
                _ticks_counter.labels(provider="angel").inc()

            event = {
                "source": "angel",
                "instrument_token": str(message.get("token", "")),
                "tradingsymbol": str(message.get("trading_symbol", "")),
                "last_price": price,
                "oi": int(message.get("open_interest", 0)),
                "volume": int(message.get("volume_trade_for_the_day", 0)),
                "timestamp_ms": 0,
            }
            if self._producer:
                asyncio.get_event_loop().create_task(
                    self._publish(event, str(message.get("token", "")))
                )
        except Exception as exc:
            log.error("angel on_data error: %s", exc)

    def on_error(self, ws: object, error: object) -> None:
        log.error("angel websocket error: %s", error)
        if _errors_counter:
            _errors_counter.labels(provider="angel").inc()

    async def _publish(self, event: dict, key: str) -> None:
        if self._producer:
            import json

            payload = json.dumps(event).encode()
            await self._producer.send("flow.raw", value=payload, key=key.encode())  # type: ignore[union-attr]

    async def get_instruments(self) -> list[dict]:
        return []
