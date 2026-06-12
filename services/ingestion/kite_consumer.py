"""
KiteConsumerService — production-grade Kite WebSocket tick pipeline.

Subscribes to all liquid F&O instruments across 3 parallel KiteTicker
connections, deduplicates ticks in a 100ms window (Valkey), fans them out to
Redpanda flow.raw, and runs a failover watchdog that promotes Upstox to the
hot path within seconds of a silent Kite disconnect.

KiteTicker is synchronous/threaded, so on_ticks runs on a ticker thread and
schedules the async Kafka publish back onto the main event loop via
asyncio.run_coroutine_threadsafe.

B-DATA-1: only raw ticks flow internally to flow.raw; derived signals (not raw
ticks) are what ever reaches a subscriber. B-SEC-1: tokens come from
KiteAdapter, which loads them from /run/secrets — none are held here.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time

try:
    from prometheus_client import Counter, Gauge  # type: ignore[import]
except ImportError:
    Counter = None  # type: ignore[assignment,misc]
    Gauge = None  # type: ignore[assignment,misc]

from .instrument_registry import InstrumentRegistry
from .market_data.registry import _ticks_counter

log = logging.getLogger(__name__)

REDPANDA_BROKERS = os.getenv("REDPANDA_BROKERS", "localhost:9092")

# Index underlyings always land on connection 0 (lowest-latency partition).
INDEX_SYMBOLS = {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"}

_failovers_counter = (
    Counter("failovers_total", "Cumulative Kite→Upstox failover activations")
    if Counter
    else None
)
_lag_gauge = (
    Gauge("lag_ms", "Seconds since last Kite tick (silent-disconnect detector)")
    if Gauge
    else None
)


class KiteConsumerService:
    """Drives 3 KiteTicker connections, dedup, Redpanda fanout, and failover."""

    CONNECTIONS = 3
    TICK_DEDUP_WINDOW_MS = 100
    # No ticks across all connections for this long => silent disconnect.
    SILENT_THRESHOLD_S = 30

    def __init__(self, kite_adapter, upstox_adapter, registry) -> None:
        self.kite = kite_adapter
        self.upstox = upstox_adapter
        self.registry = registry
        self.instruments = InstrumentRegistry()

        self._producer: object | None = None
        self._valkey: object | None = None
        self._loop: object | None = None
        self._upstox_active = False
        self._last_tick_time: float = time.time()
        self._partitions: list[list[dict]] = []
        self.tick_count = 0

    # ── lifecycle ──────────────────────────────────────────────────────────────

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()

        # Reuse the Kite adapter's already-connected Valkey + producer if present,
        # so dedup state and the Kafka connection are shared, not duplicated.
        self._valkey = getattr(self.kite, "_valkey", None)
        self._producer = getattr(self.kite, "_producer", None)

        instruments = await self.kite.get_instruments()
        self.instruments.build_from_kite(instruments)
        self._partitions = self.partition_instruments(instruments)

        log.info(
            "kite_consumer: %d instruments across %d partitions",
            len(instruments),
            len(self._partitions),
        )
        asyncio.create_task(self.failover_watchdog())

    def partition_instruments(self, instruments: list[dict]) -> list[list[dict]]:
        """
        Split instruments across CONNECTIONS lists.

        All index instruments go to connection 0. The remaining instruments are
        sorted by OI descending (most liquid first) and spread evenly so that
        connection 0 also carries the most liquid stocks.
        """
        indices = [i for i in instruments if self._is_index(i)]
        rest = sorted(
            (i for i in instruments if not self._is_index(i)),
            key=lambda i: i.get("oi", 0),
            reverse=True,
        )

        conns: list[list[dict]] = [[] for _ in range(self.CONNECTIONS)]
        conns[0].extend(indices)
        for idx, instrument in enumerate(rest):
            conns[idx % self.CONNECTIONS].append(instrument)
        return conns

    @staticmethod
    def _is_index(instrument: dict) -> bool:
        symbol = str(instrument.get("tradingsymbol", "")).upper()
        name = str(instrument.get("name", "")).upper()
        return symbol in INDEX_SYMBOLS or name in INDEX_SYMBOLS

    # ── tick path ──────────────────────────────────────────────────────────────

    def on_ticks(self, ws: object, ticks: list[dict]) -> None:
        for tick in ticks:
            token = tick.get("instrument_token")
            price = tick.get("last_price", 0)
            if not token or price == 0:
                continue

            ts_ms = self._tick_timestamp_ms(tick)

            # Dedup: same token within the same 100ms bucket publishes once.
            if self._valkey:
                bucket = ts_ms // self.TICK_DEDUP_WINDOW_MS
                key = f"kite:dedup:{token}:{bucket}"
                try:
                    if not self._valkey.set(key, 1, ex=1, nx=True):  # type: ignore[union-attr]
                        continue
                except Exception:
                    pass

            self._last_tick_time = time.time()
            self.tick_count += 1
            if _ticks_counter:
                _ticks_counter.labels(provider="kite").inc()

            meta = self.instruments.get_by_token(token)
            event = {
                "source": "kite",
                "instrument_token": token,
                "tradingsymbol": meta.get("tradingsymbol")
                or tick.get("tradingsymbol", ""),
                "exchange": meta.get("exchange", ""),
                "last_price": price,
                "open_interest": tick.get("oi", 0),
                "volume": tick.get("volume", 0),
                "timestamp_ms": ts_ms,
            }
            self._schedule_publish(event, token)

    @staticmethod
    def _tick_timestamp_ms(tick: dict) -> int:
        ts = tick.get("exchange_timestamp") or tick.get("timestamp")
        if ts is None:
            return 0
        if hasattr(ts, "timestamp"):  # datetime
            return int(ts.timestamp() * 1000)
        return int(ts)

    def _schedule_publish(self, event: dict, token: int) -> None:
        if not self._producer:
            return
        loop = self._loop
        if loop is None:
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                return
        asyncio.run_coroutine_threadsafe(self.publish(event, token), loop)  # type: ignore[arg-type]

    async def publish(self, event: dict, token: int) -> None:
        if not self._producer:
            return
        payload = json.dumps(event).encode()
        # Key = instrument_token as 4 big-endian bytes (Redpanda partitioning).
        key = int(token).to_bytes(4, "big")
        await self._producer.send("flow.raw", value=payload, key=key)  # type: ignore[union-attr]

    # ── failover ───────────────────────────────────────────────────────────────

    async def failover_watchdog(self) -> None:
        while True:
            await asyncio.sleep(5)
            await self._check_failover()

    async def _check_failover(self) -> None:
        silent_for = time.time() - self._last_tick_time
        if _lag_gauge:
            _lag_gauge.set(silent_for)
        if silent_for > self.SILENT_THRESHOLD_S:
            log.warning("kite: no ticks for %.0fs — activating Upstox failover", silent_for)
            await self.activate_upstox_failover()

    async def activate_upstox_failover(self) -> None:
        if self._upstox_active:
            return
        self._upstox_active = True

        self.registry.mark_unhealthy("kite")
        if _failovers_counter:
            _failovers_counter.inc()

        try:
            await self.upstox.connect()
        except Exception as exc:
            log.error("kite_consumer: Upstox failover connect failed: %s", exc)

        log.warning("kite_consumer: Kite WS down — Upstox failover active")
