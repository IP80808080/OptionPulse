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
    CongressionalTrade,
    DarkPoolPrint,
    EarningsEvent,
    Form4Filing,
    InstitutionalHolding,
    MacroSnapshot,
    NewsItem,
    OffExchangeVolume,
    OptionChain,
    PutCallRatio,
    ShortInterest,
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

    # ── Enhanced enrichment (free stack v2) ───────────────────────────────────

    @abstractmethod
    async def put_call_ratio(self) -> PutCallRatio | None:
        """
        CBOE daily put/call ratios (equity, index, total).
        Market-wide sentiment: high equity P/C + dark pool print = fear + stealth.
        Source: CBOE official data (free, no auth).
        """

    @abstractmethod
    async def short_interest(self, underlying: str) -> ShortInterest | None:
        """
        FINRA bi-monthly short interest for the underlying.
        High short float + large dark pool print = squeeze setup context.
        Source: FINRA short interest reports (free, bi-monthly).
        """

    @abstractmethod
    async def off_exchange_volume(self, underlying: str) -> OffExchangeVolume | None:
        """
        FINRA ATS Transparency weekly off-exchange volume for the underlying.
        Tells us how heavily a stock trades in dark pools vs lit markets.
        Source: FINRA Rule 4552 ATS data (free, weekly).
        """

    @abstractmethod
    async def institutional_holdings(self, underlying: str) -> list[InstitutionalHolding]:
        """
        SEC 13F institutional positions for the underlying (most recent quarter).
        Context: which big funds own this stock — potential source of dark pool prints.
        Source: SEC EDGAR 13F filings (free, quarterly, T+45 days).
        """

    @abstractmethod
    async def congressional_trades(self, lookahead_days: int = 30) -> list[CongressionalTrade]:
        """
        Recent House/Senate member trades (legally required disclosure).
        Strong signal: politician trades + dark pool + options in same ticker.
        Source: House/Senate disclosure portals via Quiver Quantitative (free).
        """

    @abstractmethod
    async def macro_snapshot(self) -> MacroSnapshot | None:
        """
        Key macro indicators: risk-free rate, 10Y yield, VIX close.
        Used for options pricing context and 0DTE fear-gauge enrichment.
        Source: FRED API (Federal Reserve, free, no auth required).
        """

    @abstractmethod
    async def news_stream(self) -> AsyncIterator[NewsItem]:
        """
        Real-time financial news headlines with ticker tagging.
        Correlates unusual flow with news events for narrative enrichment.
        Source: Alpaca News API (free tier, no credit card).
        """
