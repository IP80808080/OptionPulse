"""
MarketDataProvider — the vendor-agnostic interface.

All application code (ingestion, enrichment) imports this protocol and
calls get_provider() from registry.py. No application code ever imports
a concrete adapter directly.

To add a new vendor: implement MarketDataProvider, register in registry.py.
To swap vendors: set DATA_VENDOR= in the environment. Zero code changes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import AsyncIterator

from .models import (
    DarkPoolPrint,
    EarningsEvent,
    Form4Filing,
    OptionChain,
)


class MarketDataProvider(ABC):
    """Vendor-agnostic market data contract. Depend on this, never on adapters."""

    # ── Identity ──────────────────────────────────────────────────────────────

    @property
    @abstractmethod
    def vendor_name(self) -> str:
        """Human-readable vendor identifier (used in logs and metrics)."""

    @property
    @abstractmethod
    def is_realtime(self) -> bool:
        """True if options data is real-time (sub-15-min latency)."""

    @property
    @abstractmethod
    def data_delay_seconds(self) -> int:
        """Nominal data delay in seconds. 0 = real-time, 900 = 15-min delayed."""

    # ── Options ───────────────────────────────────────────────────────────────

    @abstractmethod
    async def option_chain(self, underlying: str) -> OptionChain:
        """
        Return the current (or most-recently available) option chain for
        the given underlying. Includes all expirations and strikes with
        greeks where available.

        On the free stack this is 15-min delayed; on paid it is real-time.
        The returned OptionChain.ts reflects when the data was captured.
        """

    # ── Dark pool / off-exchange ───────────────────────────────────────────

    @abstractmethod
    async def dark_pool_stream(self) -> AsyncIterator[DarkPoolPrint]:
        """
        Async generator of off-exchange (dark pool / TRF) prints.

        On the free stack this yields simulated prints (is_simulated=True).
        On paid vendors this yields real per-print attributed data.

        INVARIANT: is_simulated must be False in production. If your monitoring
        sees is_simulated=True on a live feed, the DATA_VENDOR config is wrong.
        """

    # ── Enrichment ────────────────────────────────────────────────────────────

    @abstractmethod
    async def form4_stream(self) -> AsyncIterator[Form4Filing]:
        """
        Async generator of SEC Form 4 insider transaction filings.

        Sourced from SEC EDGAR on all stack configurations — this source
        is production-quality at zero cost and never needs to be replaced.
        """

    @abstractmethod
    async def earnings_calendar(self, lookahead_days: int = 7) -> list[EarningsEvent]:
        """
        Upcoming earnings events within lookahead_days from today.

        Used for the 0DTE context enrichment: an option expiring on an
        earnings date is qualitatively different from one that is not.
        """

    @abstractmethod
    async def iv_percentile(self, underlying: str) -> float | None:
        """
        30-day IV percentile for the underlying (0–100), or None if
        insufficient data is available.

        On the free stack, derived in-process from the options chain
        relative to a 30-day rolling baseline. Accuracy is within ~1
        percentile of dedicated IV feeds at zero incremental cost.
        """
