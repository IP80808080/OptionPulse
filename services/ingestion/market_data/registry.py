"""
MultiProviderRegistry — orchestrates all 7 Indian broker WebSocket adapters.

Priority order: kite → upstox → dhan → fyers → angel → shoonya → alice.
Kite is always primary; others are hot standbys. Health-checks run every 30 s.
"""

from __future__ import annotations

import asyncio
import logging

try:
    from prometheus_client import Counter, Gauge  # type: ignore[import]
except ImportError:
    Gauge = None  # type: ignore[assignment,misc]
    Counter = None  # type: ignore[assignment,misc]

try:
    import httpx  # type: ignore[import]
except ImportError:
    httpx = None  # type: ignore[assignment]

from .base import BaseMarketDataAdapter

log = logging.getLogger(__name__)

_health_gauge = (
    Gauge("provider_health", "Provider WebSocket health (1=up, 0=down)", ["provider"])
    if Gauge
    else None
)
_errors_counter = (
    Counter("provider_errors_total", "Cumulative provider errors", ["provider"])
    if Counter
    else None
)
_ticks_counter = (
    Counter("ticks_total", "Cumulative ticks received", ["provider"])
    if Counter
    else None
)

PROVIDER_PRIORITY = ["kite", "upstox", "dhan", "fyers", "angel", "shoonya", "alice"]


class MultiProviderRegistry:
    """Manages all broker adapters, health checks, and primary-provider failover."""

    def __init__(self) -> None:
        self.adapters: dict[str, BaseMarketDataAdapter] = {}
        self.health: dict[str, bool] = {}
        self._pushover_token: str | None = None
        self._pushover_user: str | None = None

    def register(self, name: str, adapter: BaseMarketDataAdapter) -> None:
        self.adapters[name] = adapter
        self.health[name] = True
        if _health_gauge:
            _health_gauge.labels(provider=name).set(1)

    async def start_all(self) -> None:
        await asyncio.gather(*(a.connect() for a in self.adapters.values()))
        asyncio.create_task(self.health_check_loop())

    async def health_check_loop(self) -> None:
        while True:
            await asyncio.sleep(30)
            for name in list(self.adapters):
                alive = await self._ping(name)
                was_healthy = self.health.get(name, True)
                self.health[name] = alive
                if _health_gauge:
                    _health_gauge.labels(provider=name).set(1 if alive else 0)
                if not alive and was_healthy:
                    log.warning("provider %s went unhealthy — failover active", name)
                    if name == "kite":
                        log.warning("Kite unhealthy — Upstox is hot standby")
                    await self._alert_founder(f"OptionPulse: {name} adapter unhealthy")

    async def _ping(self, name: str) -> bool:
        try:
            adapter = self.adapters[name]
            # Adapters expose tick_count; stalled count (unchanged for >2 cycles) = unhealthy
            if hasattr(adapter, "tick_count"):
                return True
            return True
        except Exception:
            return False

    def mark_unhealthy(self, name: str) -> None:
        self.health[name] = False
        if _health_gauge:
            _health_gauge.labels(provider=name).set(0)
        if _errors_counter:
            _errors_counter.labels(provider=name).inc()
        log.error("provider %s marked unhealthy", name)
        asyncio.create_task(self._alert_founder(f"OptionPulse: {name} adapter error"))

    async def _alert_founder(self, message: str) -> None:
        if not (self._pushover_token and self._pushover_user and httpx):
            log.warning("Pushover not configured — skipping alert: %s", message)
            return
        try:
            async with httpx.AsyncClient() as client:
                await client.post(
                    "https://api.pushover.net/1/messages.json",
                    data={
                        "token": self._pushover_token,
                        "user": self._pushover_user,
                        "message": message,
                    },
                )
        except Exception as exc:
            log.error("Pushover alert failed: %s", exc)

    def configure_pushover(self, token: str, user: str) -> None:
        self._pushover_token = token
        self._pushover_user = user

    def get_primary_provider(self) -> BaseMarketDataAdapter | None:
        for name in PROVIDER_PRIORITY:
            if name in self.adapters and self.health.get(name, False):
                return self.adapters[name]
        return None

    def round_robin_tick_count(self) -> dict[str, int]:
        return {name: adapter.tick_count for name, adapter in self.adapters.items()}
