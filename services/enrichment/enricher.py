"""
Enricher — joins a classified FlowEvent with IV, earnings, and Form4 context.

Three data sources:

  1. IV percentile
     Fetched live from the market data provider (options chain computed
     in-process).  Cached per-ticker with a configurable TTL (default 15 min,
     matching the 15-min delayed Polygon.io free tier).

  2. Earnings calendar
     Pre-loaded at start-up via provider.earnings_calendar(lookahead_days=60).
     Refreshed every EARNINGS_REFRESH_HOURS (default 24 h) by a background
     task.  Look-up returns days-to-next-earnings for the underlying, or None
     if no upcoming event was found.

  3. Form4 insider transactions
     Collected continuously by a background task that drains
     provider.form4_stream().  The rolling cache holds (buys, sells) per
     ticker over an approximate 30-day window that resets every
     FORM4_REFRESH_HOURS (default 4 h).

All enrichment failures are non-fatal: the enricher returns the best context
it has and logs a warning.  The consumer loop is never blocked by a slow or
failed enrichment call.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date
from time import monotonic

from .config import EnrichConfig
from .models import EnrichedEvent
from .narrative import NarrativeService

log = logging.getLogger(__name__)


class Enricher:
    def __init__(self, cfg: EnrichConfig, provider) -> None:
        self._cfg = cfg
        self._provider = provider

        # IV cache: underlying -> (iv_pct | None, monotonic_ts)
        self._iv_cache: dict[str, tuple[float | None, float]] = {}

        # Earnings lookup: ticker -> days_to_next_earnings (≥ 0)
        self._earnings_lookup: dict[str, int] = {}
        self._earnings_refreshed_at: float = 0.0

        # Form4 rolling window: ticker -> (buy_count, sell_count)
        self._form4_cache: dict[str, tuple[int, int]] = {}
        self._form4_task: asyncio.Task | None = None
        self._form4_reset_task: asyncio.Task | None = None

        self._narrative = NarrativeService()

    # ── Lifecycle ──────────────────────────────────────────────────────────────

    async def start(self) -> None:
        """Pre-warm caches and launch background tasks."""
        await self._refresh_earnings()
        self._form4_task = asyncio.create_task(self._form4_collector())
        self._form4_reset_task = asyncio.create_task(self._form4_reset_loop())
        await self._prewarm_iv()

    async def stop(self) -> None:
        for task in (self._form4_task, self._form4_reset_task):
            if task:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

    # ── Main enrichment ────────────────────────────────────────────────────────

    async def enrich(self, flow_event: dict) -> EnrichedEvent:
        """Return an EnrichedEvent from a raw FlowEvent dict off the Kafka bus."""
        underlying = flow_event.get("underlying", "")

        iv_pct = await self._get_iv_pct(underlying)

        # Refresh earnings if TTL has expired
        elapsed_h = (monotonic() - self._earnings_refreshed_at) / 3600.0
        if elapsed_h >= self._cfg.earnings_refresh_hours:
            await self._refresh_earnings()

        days_to_earnings = self._earnings_lookup.get(underlying)
        buys, sells = self._form4_cache.get(underlying, (0, 0))

        enriched = EnrichedEvent(
            id=flow_event.get("id", ""),
            ts=flow_event.get("ts", ""),
            underlying=underlying,
            expiry=flow_event.get("expiry", ""),
            zero_dte=bool(flow_event.get("zero_dte", False)),
            strike=float(flow_event.get("strike", 0.0)),
            right=flow_event.get("right", ""),
            contracts=int(flow_event.get("contracts", 0)),
            premium_usd=float(flow_event.get("premium_usd", 0.0)),
            classification=flow_event.get("classification", ""),
            side=flow_event.get("side", ""),
            side_confidence=float(flow_event.get("side_confidence", 0.0)),
            open_close=flow_event.get("open_close", "unknown"),
            iv_percentile=iv_pct,
            narrative="",  # filled below (B-AI-2: non-blocking)
            is_simulated=bool(flow_event.get("is_simulated", False)),
            days_to_earnings=days_to_earnings,
            form4_buys_30d=buys,
            form4_sells_30d=sells,
        )
        enriched.narrative = await self._narrative.generate(enriched)
        return enriched

    # ── IV percentile ──────────────────────────────────────────────────────────

    async def _get_iv_pct(self, underlying: str) -> float:
        cached = self._iv_cache.get(underlying)
        if cached is not None:
            iv, ts = cached
            if (monotonic() - ts) < self._cfg.iv_cache_ttl:
                return iv or 0.0

        try:
            iv = await self._provider.iv_percentile(underlying)
            self._iv_cache[underlying] = (iv, monotonic())
            return iv or 0.0
        except Exception as exc:
            log.warning("enricher: iv_percentile(%s) failed: %s", underlying, exc)
            self._iv_cache[underlying] = (None, monotonic())
            return 0.0

    async def _prewarm_iv(self) -> None:
        """Fetch IV for all watchlist tickers at startup so the first events are enriched."""
        for ticker in self._cfg.watchlist:
            await self._get_iv_pct(ticker)
            log.debug("enricher: pre-warmed IV for %s", ticker)

    # ── Earnings calendar ──────────────────────────────────────────────────────

    async def _refresh_earnings(self) -> None:
        try:
            events = await self._provider.earnings_calendar(lookahead_days=60)
            today = date.today()
            lookup: dict[str, int] = {}
            for ev in events:
                days = (ev.report_date - today).days
                if days < 0:
                    continue
                if ev.ticker not in lookup or days < lookup[ev.ticker]:
                    lookup[ev.ticker] = days
            self._earnings_lookup = lookup
            self._earnings_refreshed_at = monotonic()
            log.info("enricher: earnings calendar loaded (%d tickers)", len(lookup))
        except Exception as exc:
            log.warning("enricher: earnings_calendar refresh failed: %s", exc)

    # ── Form4 background collector ─────────────────────────────────────────────

    async def _form4_collector(self) -> None:
        """Drain provider.form4_stream() and maintain the rolling per-ticker cache."""
        try:
            async for filing in self._provider.form4_stream():
                ticker = filing.issuer_ticker.upper().strip()
                if not ticker or ticker == "UNKNOWN":
                    continue
                buys, sells = self._form4_cache.get(ticker, (0, 0))
                if filing.transaction_type == "P":
                    self._form4_cache[ticker] = (buys + 1, sells)
                elif filing.transaction_type == "S":
                    self._form4_cache[ticker] = (buys, sells + 1)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.warning("enricher: form4_collector exited with error: %s", exc)

    async def _form4_reset_loop(self) -> None:
        """Reset the Form4 rolling window every FORM4_REFRESH_HOURS."""
        interval = self._cfg.form4_refresh_hours * 3600
        while True:
            await asyncio.sleep(interval)
            self._form4_cache.clear()
            log.info("enricher: Form4 rolling window reset")
