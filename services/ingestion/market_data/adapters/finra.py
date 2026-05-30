"""
FINRA data adapter — short interest + ATS off-exchange volume.

Both datasets are free, official, and require no API key.

Short Interest (FINRA Rule 4560):
  - Published twice per month (settlement dates ~mid and end of month)
  - Per-ticker short interest: shares short, avg daily volume, days-to-cover
  - URL: https://www.finra.org/investors/learn-to-invest/advanced-investing/short-selling/regsho/short-interest-data

ATS Transparency (FINRA Rule 4552):
  - Published weekly
  - Per-ATS, per-security: total shares traded in dark pools that week
  - Important: this is AGGREGATE weekly volume, NOT per-print
  - Useful for: calibrating replay simulation, enrichment context ("12 dark pools
    traded NVDA last week, avg 4M shares/day off-exchange")
  - URL: https://www.finra.org/filing-reporting/trf/ats-data

NOTE ON DARK POOL PRINTS:
  FINRA Rule 4552 free data is aggregate-weekly per ATS. It CANNOT power
  per-print alerts. Per-print data requires a commercial vendor.
  This adapter is for enrichment context and replay calibration only.
"""

from __future__ import annotations

import csv
import io
import logging
from datetime import date

import aiohttp

from ..models import OffExchangeVolume, ShortInterest

log = logging.getLogger(__name__)

_FINRA_SI_URL = "https://regsho.finra.org/regsho-daily-short-sale-volume.csv"
_FINRA_ATS_BASE = "https://ats.finra.org/ats-data"
_HEADERS = {"User-Agent": "OptionPulse dev@optionpulse.io"}


class FINRAAdapter:
    """
    FINRA short interest and ATS transparency adapter.
    Free, official, no auth. Fetch once per publication cycle and cache.
    """

    async def short_interest(self, underlying: str) -> ShortInterest | None:
        """
        Fetch the most recent FINRA short interest report for the given ticker.
        Published bi-monthly; cache with 15-day TTL in Valkey.
        """
        url = f"https://regsho.finra.org/regsho-daily-short-sale-volume.csv"
        async with aiohttp.ClientSession(headers=_HEADERS) as session:
            async with session.get(url) as resp:
                if resp.status != 200:
                    log.warning("finra: short_interest fetch failed (status %s)", resp.status)
                    return None
                text = await resp.text()

        return _parse_short_interest(text, underlying)

    async def off_exchange_volume(self, underlying: str) -> OffExchangeVolume | None:
        """
        Fetch FINRA ATS weekly aggregate off-exchange volume for the given ticker.
        Published weekly; cache with 7-day TTL in Valkey.
        """
        # FINRA ATS data is available via their website as weekly CSV downloads.
        # Full implementation requires parsing the weekly ATS transparency report.
        # This stub returns None until the weekly download URL is confirmed.
        # TODO: wire to https://ats.finra.org/ats-data weekly CSV export
        log.debug("finra: off_exchange_volume not yet fully wired — returning None")
        return None


def _parse_short_interest(text: str, underlying: str) -> ShortInterest | None:
    """Parse FINRA short interest CSV for the given ticker."""
    try:
        reader = csv.DictReader(io.StringIO(text), delimiter="|")
        for row in reader:
            symbol = (row.get("Symbol") or row.get("SYMBOL") or "").strip().upper()
            if symbol != underlying.upper():
                continue

            short_vol = int(row.get("ShortVolume") or row.get("SHORT_VOLUME") or 0)
            total_vol = int(row.get("TotalVolume") or row.get("TOTAL_VOLUME") or 1)
            date_raw = row.get("Date") or row.get("DATE") or ""

            try:
                settlement = date.fromisoformat(date_raw)
            except ValueError:
                settlement = date.today()

            return ShortInterest(
                underlying=underlying,
                short_interest=short_vol,
                avg_daily_volume=total_vol,
                days_to_cover=round(short_vol / total_vol, 2) if total_vol > 0 else 0.0,
                settlement_date=settlement,
            )
    except Exception as exc:
        log.warning("finra: short_interest parse failed for %s: %s", underlying, exc)
    return None
