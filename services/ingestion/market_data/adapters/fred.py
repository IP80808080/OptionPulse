"""
Federal Reserve FRED API adapter — macro indicators.

Source: https://fred.stlouisfed.org/docs/api/fred/
Free, no credit card. API key from fred.stlouisfed.org/docs/api/api_key.html
Rate limit: 120 requests/minute.

Provides:
  - 3-month T-bill yield (DTB3)   → risk-free rate for options pricing
  - 10-year treasury yield (DGS10) → macro sentiment
  - VIX close (VIXCLS)            → fear gauge

Used for: enriching 0DTE context, options pricing accuracy, narrative grounding.
Example: "IV percentile 87, VIX at 28 (elevated) — unusual activity in a
high-fear environment."

Fetch once per day at market open; cache in Valkey with 23h TTL.
"""

from __future__ import annotations

import logging
import os
from datetime import date, datetime, timezone

import aiohttp

from ..models import MacroSnapshot

log = logging.getLogger(__name__)

_FRED_BASE = "https://api.stlouisfed.org/fred/series/observations"
_SERIES = {
    "risk_free": "DTB3",   # 3-month T-bill (annualized %)
    "ten_year": "DGS10",   # 10-year treasury
    "vix": "VIXCLS",       # CBOE VIX daily close
}


class FREDAdapter:
    """
    FRED macro indicators adapter.
    Free API key from fred.stlouisfed.org. 120 req/min.
    """

    def __init__(self) -> None:
        key = os.environ.get("FRED_API_KEY", "").strip()
        if not key:
            raise RuntimeError(
                "FRED_API_KEY is not set. "
                "Get a free key at https://fred.stlouisfed.org/docs/api/api_key.html"
            )
        self._key = key

    async def macro_snapshot(self) -> MacroSnapshot | None:
        """Fetch the three key macro indicators in parallel."""
        results: dict[str, float] = {}
        async with aiohttp.ClientSession() as session:
            for name, series_id in _SERIES.items():
                val = await self._latest(session, series_id)
                results[name] = val

        if not any(results.values()):
            return None

        return MacroSnapshot(
            risk_free_rate=results.get("risk_free", 0.0),
            ten_year_yield=results.get("ten_year", 0.0),
            vix_close=results.get("vix", 0.0),
            as_of=date.today(),
        )

    async def _latest(self, session: aiohttp.ClientSession, series_id: str) -> float:
        """Fetch the most recent observation for a FRED series."""
        params = {
            "series_id": series_id,
            "api_key": self._key,
            "file_type": "json",
            "sort_order": "desc",
            "limit": 1,
        }
        try:
            async with session.get(_FRED_BASE, params=params) as resp:
                if resp.status != 200:
                    return 0.0
                data = await resp.json()
            obs = data.get("observations", [])
            if not obs:
                return 0.0
            val = obs[0].get("value", ".")
            return float(val) if val != "." else 0.0
        except Exception as exc:
            log.warning("fred: series %s fetch failed: %s", series_id, exc)
            return 0.0
