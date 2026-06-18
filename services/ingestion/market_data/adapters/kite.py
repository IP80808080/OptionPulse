"""
KiteAdapter — Zerodha Kite Connect primary broker adapter.

Primary live F&O feed. 3 WebSocket connections cover 3000 instruments across
NFO segment. The token is refreshed out-of-process by the jugaad token-manager
(the single writer) into /run/tokens/kite_token; this adapter watches that file
and reconnects its WebSockets when the token changes. `refresh_session()` remains
for manual/jugaad-driven refresh. Ticks are deduplicated (100ms window via Valkey)
before publishing to Redpanda.
"""

from __future__ import annotations

import asyncio
import logging
import os
import tempfile
from pathlib import Path

try:
    from kiteconnect import KiteConnect, KiteTicker  # type: ignore[import]
except ImportError:
    KiteConnect = None  # type: ignore[assignment,misc]
    KiteTicker = None  # type: ignore[assignment,misc]

try:
    from aiokafka import AIOKafkaProducer  # type: ignore[import]
except ImportError:
    AIOKafkaProducer = None  # type: ignore[assignment,misc]

try:
    import valkey  # type: ignore[import]
except ImportError:
    try:
        import redis as valkey  # type: ignore[import,no-redef]
    except ImportError:
        valkey = None  # type: ignore[assignment]

from ..base import BaseMarketDataAdapter
from ..registry import _errors_counter, _ticks_counter
from ..reload import TickLiveness, watch_token_file

log = logging.getLogger(__name__)

REDPANDA_BROKERS = os.getenv("REDPANDA_BROKERS", "localhost:9092")
VALKEY_URL = os.getenv("VALKEY_URL", "redis://localhost:6379")

# Partition instruments across 3 WebSocket connections (Kite limit: 1000/connection)
_PARTITION_SIZE = 1000


class KiteAdapter(BaseMarketDataAdapter):
    """Zerodha Kite Connect adapter — primary Indian F&O data source."""

    @property
    def name(self) -> str:
        return "kite"

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        access_token_path: str = "/run/tokens/kite_token",
    ) -> None:
        self.api_key = api_key
        self.api_secret = api_secret
        self.token_path = Path(access_token_path)
        self.tick_count = 0
        self._kite: object | None = None
        self._tickers: list[object] = []
        self._producer: object | None = None
        self._valkey: object | None = None
        self._loop: object | None = None
        self._token_partitions: list = []
        self._liveness = TickLiveness()

    def _load_access_token(self) -> str:
        return self.token_path.read_text().strip()

    def _init_kite(self) -> None:
        token = self._load_access_token()
        if KiteConnect:
            self._kite = KiteConnect(api_key=self.api_key)
            self._kite.set_access_token(token)  # type: ignore[union-attr]

    async def connect(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._init_kite()

        if valkey:
            self._valkey = valkey.from_url(VALKEY_URL, decode_responses=True)  # type: ignore[union-attr]

        if AIOKafkaProducer:
            self._producer = AIOKafkaProducer(bootstrap_servers=REDPANDA_BROKERS)
            await self._producer.start()  # type: ignore[union-attr]

        instruments = await self.get_instruments()
        tokens = [i["instrument_token"] for i in instruments]

        partitions = [
            tokens[i : i + _PARTITION_SIZE]
            for i in range(0, len(tokens), _PARTITION_SIZE)
        ]

        if KiteTicker:
            access_token = self._load_access_token()
            for partition in partitions[:3]:
                ticker = KiteTicker(self.api_key, access_token)
                ticker.on_ticks = self.on_ticks
                ticker.on_connect = lambda ws, response: ws.subscribe(partition)
                ticker.on_error = lambda ws, code, reason: self._on_error(code, reason)
                ticker.on_close = lambda ws, code, reason: log.warning(
                    "kite ticker closed: %s %s", code, reason
                )
                self._tickers.append(ticker)
                asyncio.create_task(asyncio.to_thread(ticker.connect))

        # jugaad (the single token writer) refreshes /run/tokens/kite_token
        # out-of-process; watch it and reconnect the live sockets on change.
        if KiteTicker:
            self._token_partitions = partitions[:3]
            asyncio.create_task(
                watch_token_file(self.token_path, self._reconnect_tickers)
            )

        log.info("kite: started %d WebSocket partitions", len(self._tickers))

    async def _reconnect_tickers(self) -> None:
        """Tear down live tickers and reconnect with the freshly-written token."""
        log.info("kite: token changed on disk — reconnecting WebSockets")
        for ticker in self._tickers:
            try:
                ticker.close()  # type: ignore[union-attr]
            except Exception:
                pass
        self._tickers = []
        self._init_kite()
        if not KiteTicker:
            return
        access_token = self._load_access_token()
        for partition in getattr(self, "_token_partitions", []):
            ticker = KiteTicker(self.api_key, access_token)
            ticker.on_ticks = self.on_ticks
            ticker.on_connect = lambda ws, response: ws.subscribe(partition)
            ticker.on_error = lambda ws, code, reason: self._on_error(code, reason)
            ticker.on_close = lambda ws, code, reason: log.warning(
                "kite ticker closed: %s %s", code, reason
            )
            self._tickers.append(ticker)
            asyncio.create_task(asyncio.to_thread(ticker.connect))

    def on_ticks(self, ws: object, ticks: list[dict]) -> None:
        for tick in ticks:
            token = tick.get("instrument_token")
            price = tick.get("last_price", 0)
            ts_ms = tick.get("timestamp", 0)

            if not token or price == 0:
                continue

            # Dedup: skip if same token+100ms bucket already seen
            if self._valkey:
                bucket = ts_ms // 100
                key = f"kite:dedup:{token}:{bucket}"
                try:
                    if not self._valkey.set(key, 1, ex=1, nx=True):  # type: ignore[union-attr]
                        continue
                except Exception:
                    pass

            self.tick_count += 1
            self._liveness.mark_tick()  # post-connect liveness: feed is alive
            if _ticks_counter:
                _ticks_counter.labels(provider="kite").inc()

            event = {
                "source": "kite",
                "instrument_token": token,
                "tradingsymbol": tick.get("tradingsymbol", ""),
                "last_price": price,
                "oi": tick.get("oi", 0),
                "volume": tick.get("volume", 0),
                "timestamp_ms": ts_ms,
            }

            if self._producer:
                loop = self._loop
                if loop is None:
                    try:
                        loop = asyncio.get_running_loop()
                    except RuntimeError:
                        loop = None
                if loop:
                    asyncio.run_coroutine_threadsafe(
                        self._publish(event, token),
                        loop,  # type: ignore[arg-type]
                    )

    async def _publish(self, event: dict, key: int) -> None:
        if self._producer:
            import json

            payload = json.dumps(event).encode()
            await self._producer.send("flow.raw", value=payload, key=str(key).encode())  # type: ignore[union-attr]

    def _on_error(self, code: object, reason: object) -> None:
        log.error("kite ticker error: %s %s", code, reason)
        if _errors_counter:
            _errors_counter.labels(provider="kite").inc()

    async def refresh_session(self) -> None:
        if not self._kite:
            return
        try:
            request_token = self.token_path.with_suffix(".request").read_text().strip()
            data = self._kite.generate_session(request_token, api_secret=self.api_secret)  # type: ignore[union-attr]
            new_token = data["access_token"]
            tmp = tempfile.NamedTemporaryFile(
                mode="w", dir=self.token_path.parent, delete=False
            )
            tmp.write(new_token)
            tmp.close()
            os.replace(tmp.name, self.token_path)
            log.info("kite: session refreshed")
        except Exception as exc:
            log.error("kite: session refresh failed: %s", exc)

    async def get_instruments(self) -> list[dict]:
        if not self._kite:
            return []
        try:
            if self._valkey:
                import json

                cached = self._valkey.get("instruments:kite")  # type: ignore[union-attr]
                if cached:
                    return json.loads(cached)

            raw = await asyncio.to_thread(self._kite.instruments, "NFO")  # type: ignore[union-attr]
            instruments = [
                {
                    "instrument_token": i["instrument_token"],
                    "tradingsymbol": i["tradingsymbol"],
                    "exchange": i["exchange"],
                    "expiry": str(i.get("expiry", "")),
                    "strike": float(i.get("strike", 0)),
                    "lot_size": int(i.get("lot_size", 1)),
                    "segment": i.get("segment", ""),
                }
                for i in raw
                if i.get("segment") in ("NFO-OPT", "NFO-FUT", "BFO-OPT", "BFO-FUT")
            ]

            if self._valkey:
                import json

                self._valkey.setex("instruments:kite", 86400, json.dumps(instruments))  # type: ignore[union-attr]

            return instruments
        except Exception as exc:
            log.error("kite: get_instruments failed: %s", exc)
            return []
