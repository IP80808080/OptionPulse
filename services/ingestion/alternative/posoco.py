"""
POSOCOScraper — daily all-India power-generation proxy for industrial demand.

POSOCO (now Grid-India) publishes a daily report of region-wise generation in
million units (MU). Generation running well above/below its 30-day average is a
read on industrial activity, which the founder maps onto power-sector names.

Emits POWER_HIGH / POWER_LOW (tier_min=0). Related tickers: NTPC, POWERGRID,
TATAPOWER, JSWENERGY, ADANIPOWER.
"""

from __future__ import annotations

import logging

from . import AltDataScraper, parse_table_rows, to_float

log = logging.getLogger(__name__)

# Regions POSOCO reports; "all india"/"total" rows take precedence over the sum.
_REGIONS = {"north", "south", "east", "west", "northeast", "north east"}
_TOTAL_LABELS = {"all india", "total", "all-india", "grand total"}


class POSOCOScraper(AltDataScraper):
    """Scrapes the POSOCO daily generation report and classifies demand."""

    SOURCE = "POSOCO"

    URL = "https://posoco.in/reports/daily-reports/"
    SIGNAL_THRESHOLD_HIGH = 1.15  # >15% above 30-day avg = high industrial demand
    SIGNAL_THRESHOLD_LOW = 0.85   # >15% below 30-day avg = industrial slowdown
    RELATED_TICKER = "NTPC"

    @staticmethod
    def parse_generation_html(html: str) -> dict:
        """
        Parse a region/MU table into generation totals.

        Returns {total_mu, north_mu, south_mu, east_mu, west_mu}. ``total_mu``
        comes from an explicit total row when present, else the sum of regions.
        """
        by_region: dict[str, float] = {}
        total_explicit: float | None = None
        for cells in parse_table_rows(html):
            if len(cells) < 2:
                continue
            label = cells[0].lower().strip()
            value = to_float(cells[1])
            if label in _TOTAL_LABELS:
                total_explicit = value
            elif label in _REGIONS:
                key = label.replace(" ", "")
                by_region[key] = value

        total = total_explicit if total_explicit is not None else sum(by_region.values())
        return {
            "total_mu": total,
            "north_mu": by_region.get("north", 0.0),
            "south_mu": by_region.get("south", 0.0),
            "east_mu": by_region.get("east", 0.0),
            "west_mu": by_region.get("west", 0.0),
        }

    async def fetch_daily_generation(self) -> dict:
        """Fetch + parse the latest daily generation report ({} on error)."""
        html = await self._fetch_text(self.URL)
        if not html:
            return {}
        return self.parse_generation_html(html)

    def classify(self, data: dict, thirty_day_avg: float) -> str | None:
        """POWER_HIGH above the high threshold, POWER_LOW below the low one, else None."""
        if not data or not thirty_day_avg:
            return None
        ratio = data.get("total_mu", 0.0) / thirty_day_avg
        if ratio > self.SIGNAL_THRESHOLD_HIGH:
            return "POWER_HIGH"
        if ratio < self.SIGNAL_THRESHOLD_LOW:
            return "POWER_LOW"
        return None

    async def run_daily(self) -> None:  # Cron: 09:00 IST weekdays
        data = await self.fetch_daily_generation()
        if not data:
            return
        self._store_metric("generation_mu", data["total_mu"], data)
        avg = self._rolling_avg("generation_mu", 30)
        signal = self.classify(data, avg) if avg else None
        if signal:
            self._emit(signal, self.RELATED_TICKER, confidence=60.0)
