"""
AliceBlueAdapter — Alice Blue ANT API failover adapter (#6).

Unlimited WebSocket instruments (no stated cap). Supports MCX segment.
Session valid until midnight; uses alice.get_session_id() to authenticate.
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

try:
    from alice_blue import AliceBlue  # type: ignore[import]
except ImportError:
    AliceBlue = None  # type: ignore[assignment,misc]

try:
    from aiokafka import AIOKafkaProducer  # type: ignore[import]
except ImportError:
    AIOKafkaProducer = None  # type: ignore[assignment,misc]

from ..base import BaseMarketDataAdapter
from ..registry import _ticks_counter
from ..reload import consume_reauth

log = logging.getLogger(__name__)

REDPANDA_BROKERS = os.getenv("REDPANDA_BROKERS", "localhost:9092")


class AliceBlueAdapter(BaseMarketDataAdapter):
    """Alice Blue ANT API adapter — failover #6, unlimited WebSocket instruments."""

    @property
    def name(self) -> str:
        return "alice"

    def __init__(
        self,
        user_id_path: str = "/run/secrets/alice_user_id",
        api_key_path: str = "/run/secrets/alice_api_key",
        password_path: str = "/run/secrets/alice_password",
    ) -> None:
        self.user_id_path = Path(user_id_path)
        self.api_key_path = Path(api_key_path)
        self.password_path = Path(password_path)
        self.tick_count = 0
        self._producer: object | None = None
        self._alice: object | None = None

    def _authenticate(self) -> None:
        if not AliceBlue:
            return
        user_id = self.user_id_path.read_text().strip()
        api_key = self.api_key_path.read_text().strip()
        password = self.password_path.read_text().strip()
        self._alice = AliceBlue(user_id=user_id, api_key=api_key, password=password)
        self._alice.get_session_id()  # type: ignore[union-attr]

    async def connect(self) -> None:
        if AIOKafkaProducer:
            self._producer = AIOKafkaProducer(bootstrap_servers=REDPANDA_BROKERS)
            await self._producer.start()  # type: ignore[union-attr]

        await asyncio.to_thread(self._authenticate)

        if self._alice:
            self._alice.start_websocket(  # type: ignore[union-attr]
                on_tick=self.on_message,
                run_in_background=True,
            )
            instruments = await self.get_instruments()
            subscribe_list = [
                self._alice.get_instrument_by_symbol("NFO", i["tradingsymbol"])  # type: ignore[union-attr]
                for i in instruments
                if i.get("tradingsymbol")
            ]
            self._alice.subscribe(subscribe_list)  # type: ignore[union-attr]

        asyncio.create_task(
            consume_reauth("alice", self._reauth, brokers_servers=REDPANDA_BROKERS)
        )

        log.info("alice: started WebSocket (unlimited instrument cap)")

    async def _reauth(self) -> None:
        log.info("alice: reauth signal — re-running session login")
        await asyncio.to_thread(self._authenticate)

    def on_message(self, tick: dict) -> None:
        try:
            price = float(tick.get("price", 0))
            if price == 0:
                return

            self.tick_count += 1
            if _ticks_counter:
                _ticks_counter.labels(provider="alice").inc()

            event = {
                "source": "alice",
                "instrument_token": str(tick.get("instrument_token", "")),
                "tradingsymbol": str(tick.get("symbol", "")),
                "last_price": price,
                "oi": int(tick.get("oi", 0)),
                "volume": int(tick.get("volume", 0)),
                "timestamp_ms": 0,
            }
            if self._producer:
                asyncio.get_event_loop().create_task(
                    self._publish(event, str(tick.get("instrument_token", "")))
                )
        except Exception as exc:
            log.error("alice on_message error: %s", exc)

    async def _publish(self, event: dict, key: str) -> None:
        if self._producer:
            import json

            payload = json.dumps(event).encode()
            await self._producer.send("flow.raw", value=payload, key=key.encode())  # type: ignore[union-attr]

    async def get_instruments(self) -> list[dict]:
        if not self._alice:
            return []
        try:
            raw = await asyncio.to_thread(
                self._alice.get_instrument_for_fno, underlying="NSE"  # type: ignore[union-attr]
            )
            return [
                {
                    "instrument_token": str(i.token) if hasattr(i, "token") else "",
                    "tradingsymbol": str(i.symbol) if hasattr(i, "symbol") else "",
                    "exchange": "NSE",
                    "expiry": str(getattr(i, "expiry", "")),
                    "strike": float(getattr(i, "strike", 0)),
                    "lot_size": int(getattr(i, "lot_size", 1)),
                    "segment": "NFO",
                }
                for i in (raw or [])
            ]
        except Exception as exc:
            log.error("alice get_instruments failed: %s", exc)
            return []
