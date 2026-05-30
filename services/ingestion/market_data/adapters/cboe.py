"""
CBOE official data adapter — put/call ratios and VIX term structure.

Source: https://www.cboe.com/us/options/market_statistics/daily/
Free, no signup, no API key. Official exchange data.

Provides:
  - Daily equity/index/total put/call ratios  → market sentiment gauge
  - VIX, VIX3M, VIX6M, VVIX                 → fear term structure
  - Historical vol surface (batch download)   → IV percentile baseline seeding

The put/call ratio is one of the most watched contrarian sentiment indicators.
When equity P/C spikes above 0.9 and a large dark pool print hits in the same
session, it signals fear + institutional stealth positioning.
"""

from __future__ import annotations

import csv
import io
import logging
from datetime import date, datetime, timezone

import aiohttp

from ..models import PutCallRatio

log = logging.getLogger(__name__)

# CBOE publishes daily stats as a downloadable CSV
_CBOE_PC_URL = "https://www.cboe.com/us/options/market_statistics/daily/download/?report=DPC"
_CBOE_VIX_URL = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"

_HEADERS = {"User-Agent": "OptionPulse dev@optionpulse.io"}


class CBOEAdapter:
    """
    CBOE official market statistics adapter.
    No auth, no rate limit concerns — one fetch per day is all that's needed.
    Cache result in Valkey with 12h TTL.
    """

    async def put_call_ratio(self) -> PutCallRatio | None:
        """Fetch today's CBOE put/call ratios."""
        async with aiohttp.ClientSession(headers=_HEADERS) as session:
            async with session.get(_CBOE_PC_URL) as resp:
                if resp.status != 200:
                    log.warning("cboe: put_call_ratio fetch failed (status %s)", resp.status)
                    return None
                text = await resp.text()

        return _parse_pc_csv(text)

    async def vix_close(self) -> float | None:
        """Fetch the most recent VIX closing value from CBOE history CSV."""
        async with aiohttp.ClientSession(headers=_HEADERS) as session:
            async with session.get(_CBOE_VIX_URL) as resp:
                if resp.status != 200:
                    return None
                text = await resp.text()

        reader = csv.DictReader(io.StringIO(text))
        rows = list(reader)
        if not rows:
            return None
        last = rows[-1]
        try:
            return float(last.get("CLOSE", 0))
        except (ValueError, TypeError):
            return None


def _parse_pc_csv(text: str) -> PutCallRatio | None:
    """
    Parse CBOE daily put/call CSV.
    Expected columns: DATE, PC_CALL, PC_PUT, PC_EQUITY_CALL, PC_EQUITY_PUT,
                      PC_INDEX_CALL, PC_INDEX_PUT, PC_TOTAL
    """
    try:
        reader = csv.DictReader(io.StringIO(text))
        rows = list(reader)
        if not rows:
            return None
        row = rows[-1]

        def _ratio(calls: str, puts: str) -> float:
            c = float(row.get(calls, 0) or 0)
            p = float(row.get(puts, 0) or 0)
            return round(p / c, 3) if c > 0 else 0.0

        date_raw = row.get("DATE", "")
        try:
            as_of = datetime.strptime(date_raw, "%m/%d/%Y").date()
        except ValueError:
            as_of = date.today()

        return PutCallRatio(
            equity_ratio=_ratio("PC_EQUITY_CALL", "PC_EQUITY_PUT"),
            index_ratio=_ratio("PC_INDEX_CALL", "PC_INDEX_PUT"),
            total_ratio=_ratio("PC_CALL", "PC_PUT"),
            as_of=as_of,
        )
    except Exception as exc:
        log.warning("cboe: put/call parse failed: %s", exc)
        return None
