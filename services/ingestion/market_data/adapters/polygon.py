"""
Polygon.io adapters — free tier and paid tier.

Free tier (PolygonFreeAdapter):
  - Free signup at polygon.io — no credit card required
  - 5 API calls/minute hard cap
  - Options snapshot with greeks: yes (15-min delay intraday)
  - Equity NBBO: yes (15-min delay)
  - Dark pool / TRF: not available on free tier
  - Historical depth: 2 years

Paid tier (PolygonPaidProvider):
  - Used when DATA_VENDOR=polygon_paid
  - Real-time options + TRF data (Options Advanced plan, ~$199/mo)
  - WebSocket streaming enabled

Both adapters use the same POLYGON_API_KEY env var;
the plan attached to that key determines what data is accessible.
"""

from __future__ import annotations

import logging
import os
from datetime import date, datetime, timezone
from typing import AsyncIterator

import aiohttp

from ..base import MarketDataProvider
from ..models import (
    DarkPoolPrint,
    EarningsEvent,
    Form4Filing,
    OptionChain,
    OptionQuote,
    OptionRight,
)

log = logging.getLogger(__name__)

_POLYGON_BASE = "https://api.polygon.io"


def _require_key() -> str:
    key = os.environ.get("POLYGON_API_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "POLYGON_API_KEY is not set. "
            "Get a free key at https://polygon.io (no credit card required)."
        )
    return key


# ── Free tier adapter (used inside FreeStackProvider) ─────────────────────────

class PolygonFreeAdapter:
    """
    Polygon.io free-tier REST adapter for options chains and equity quotes.
    Rate limit: 5 calls/minute. Use Valkey cache to stay within limit.
    """

    def __init__(self) -> None:
        self._key = _require_key()

    async def option_chain(self, underlying: str) -> OptionChain:
        """
        Fetch options snapshot for all contracts on the given underlying.

        Uses the /v3/snapshot/options/{underlyingAsset} endpoint which
        returns the full chain (all expirations, strikes, greeks) in one
        call — critical for staying within the 5 calls/minute limit.
        """
        params = {"apiKey": self._key, "limit": 250}

        async with aiohttp.ClientSession() as session:
            # Options snapshot (all contracts)
            snap_url = f"{_POLYGON_BASE}/v3/snapshot/options/{underlying}"
            async with session.get(snap_url, params=params) as resp:
                resp.raise_for_status()
                snap = await resp.json()

            # Equity spot price (last trade)
            spot_url = f"{_POLYGON_BASE}/v2/last/trade/{underlying}"
            async with session.get(spot_url, params={"apiKey": self._key}) as resp:
                spot_data = await resp.json() if resp.status == 200 else {}

        spot = spot_data.get("results", {}).get("p", 0.0) or 0.0
        quotes = _parse_polygon_snapshot(underlying, snap.get("results", []))
        return OptionChain(
            underlying=underlying,
            spot_price=spot,
            ts=datetime.now(timezone.utc),
            quotes=quotes,
        )


# ── Paid tier provider (used when DATA_VENDOR=polygon_paid) ───────────────────

class PolygonPaidProvider(MarketDataProvider):
    """
    Polygon.io paid-tier provider (Options Starter $29/mo or Advanced $199/mo).

    Removes rate limits, enables WebSocket streaming, and (on Advanced)
    provides TRF / dark pool data. Configuration is identical to free —
    the same POLYGON_API_KEY env var; only the plan changes.
    """

    vendor_name = "polygon_paid"
    is_realtime = True
    data_delay_seconds = 0

    def __init__(self) -> None:
        self._key = _require_key()
        self._free = PolygonFreeAdapter()  # reuse chain-fetch logic

    async def option_chain(self, underlying: str) -> OptionChain:
        return await self._free.option_chain(underlying)

    async def dark_pool_stream(self) -> AsyncIterator[DarkPoolPrint]:
        """
        Real TRF / off-exchange print stream via Polygon WebSocket.
        Requires Options Advanced plan ($199/mo) with TRF data enabled.
        """
        # WebSocket connection to wss://socket.polygon.io/stocks
        # Subscribe to T.* (trades) and filter for conditions including
        # 0x1000 (TRF reported) which identifies off-exchange prints.
        # Full WebSocket implementation goes here in P1 ingestion work.
        raise NotImplementedError(
            "Polygon paid dark pool stream: implement WebSocket in P1 ingestion step. "
            "Subscribe to T.* on wss://socket.polygon.io/stocks, filter condition 0x1000."
        )

    async def form4_stream(self) -> AsyncIterator[Form4Filing]:
        from .sec_edgar import SECEdgarAdapter
        async for f in SECEdgarAdapter().form4_stream():
            yield f

    async def earnings_calendar(self, lookahead_days: int = 7) -> list[EarningsEvent]:
        from .alpha_vantage import AlphaVantageAdapter
        return await AlphaVantageAdapter().earnings_calendar(lookahead_days)

    async def iv_percentile(self, underlying: str) -> float | None:
        from ..free_stack import _compute_iv_percentile
        chain = await self.option_chain(underlying)
        return _compute_iv_percentile(chain)


# ── Shared parsing ─────────────────────────────────────────────────────────────

def _parse_polygon_snapshot(underlying: str, results: list[dict]) -> list[OptionQuote]:
    quotes: list[OptionQuote] = []
    for r in results:
        details = r.get("details", {})
        greeks = r.get("greeks", {})
        day = r.get("day", {})
        last_quote = r.get("last_quote", {})
        last_trade = r.get("last_trade", {})

        expiry_raw = details.get("expiration_date")
        if not expiry_raw:
            continue
        try:
            expiry = date.fromisoformat(expiry_raw)
        except ValueError:
            continue

        contract_type = details.get("contract_type", "").lower()
        right = OptionRight.CALL if contract_type == "call" else OptionRight.PUT

        iv = greeks.get("implied_volatility") or 0.0

        quotes.append(
            OptionQuote(
                underlying=underlying,
                expiry=expiry,
                strike=details.get("strike_price", 0.0),
                right=right,
                bid=last_quote.get("bid", 0.0),
                ask=last_quote.get("ask", 0.0),
                last=last_trade.get("price", 0.0),
                volume=day.get("volume", 0),
                open_interest=r.get("open_interest", 0),
                implied_volatility=float(iv),
                ts=datetime.now(timezone.utc),
            )
        )
    return quotes
