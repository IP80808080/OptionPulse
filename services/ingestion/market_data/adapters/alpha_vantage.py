"""
Alpha Vantage free-tier adapter — earnings calendar.

Free API key at alphavantage.co (no credit card, 25 calls/day limit).
Used exclusively for the earnings calendar — one bulk CSV fetch per day,
cached in Valkey for 6 hours, stays well within the 25-call/day limit.
"""

from __future__ import annotations

import csv
import io
import logging
import os
from datetime import date, datetime, timedelta, timezone

import aiohttp

from ..models import EarningsEvent

log = logging.getLogger(__name__)

_AV_BASE = "https://www.alphavantage.co/query"


class AlphaVantageAdapter:
    """
    Alpha Vantage earnings calendar adapter.
    Fetches the next 3 months of earnings events in a single CSV call.
    """

    def __init__(self) -> None:
        key = os.environ.get("ALPHA_VANTAGE_API_KEY", "").strip()
        if not key:
            raise RuntimeError(
                "ALPHA_VANTAGE_API_KEY is not set. "
                "Get a free key at https://www.alphavantage.co/support/#api-key"
            )
        self._key = key

    async def earnings_calendar(self, lookahead_days: int = 7) -> list[EarningsEvent]:
        """
        Fetch upcoming earnings events from Alpha Vantage.

        Returns events within lookahead_days of today.
        The EARNINGS_CALENDAR function returns a CSV with ~3 months of data
        so one call covers the full near-term horizon.
        """
        params = {
            "function": "EARNINGS_CALENDAR",
            "horizon": "3month",
            "apikey": self._key,
        }
        async with aiohttp.ClientSession() as session:
            async with session.get(_AV_BASE, params=params) as resp:
                if resp.status != 200:
                    log.warning("alpha_vantage: earnings_calendar returned %s", resp.status)
                    return []
                text = await resp.text()

        cutoff = date.today() + timedelta(days=lookahead_days)
        events: list[EarningsEvent] = []

        reader = csv.DictReader(io.StringIO(text))
        for row in reader:
            try:
                report_date = date.fromisoformat(row.get("reportDate", ""))
            except (ValueError, TypeError):
                continue
            if report_date > cutoff:
                continue

            eps_raw = row.get("estimate", "")
            try:
                eps = float(eps_raw) if eps_raw else None
            except ValueError:
                eps = None

            time_raw = (row.get("time") or "").lower()
            if "before" in time_raw:
                time_of_day = "before_market"
            elif "after" in time_raw:
                time_of_day = "after_market"
            else:
                time_of_day = "unknown"

            events.append(
                EarningsEvent(
                    ticker=row.get("symbol", ""),
                    report_date=report_date,
                    time_of_day=time_of_day,
                    eps_estimate=eps,
                    fiscal_quarter=row.get("fiscalDateEnding"),
                )
            )

        return events
