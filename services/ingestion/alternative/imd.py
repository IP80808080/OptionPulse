"""
IMDScraper — monsoon rainfall deviation proxy (June-September only).

IMD publishes cumulative rainfall against the Long Period Average (LPA). A large
deviation either way is a macro read on agri-exposed names: a deficit hurts rural
demand, a big surplus brings flood/crop-damage risk.

Runs only during the monsoon season (Jun-Sep). Emits MONSOON (tier_min=0).
Related tickers: RALLIS, ESCORTS, JUBLPHARMA, DABUR.
"""

from __future__ import annotations

import logging
from datetime import date

from . import AltDataScraper, parse_table_rows, to_float

log = logging.getLogger(__name__)

_MONSOON_MONTHS = {6, 7, 8, 9}  # June, July, August, September
_DEVIATION_THRESHOLD_PCT = 10.0  # |deviation| > 10% fires the signal

# Row labels IMD uses for the two figures we need.
_CUMULATIVE_LABELS = {"actual", "cumulative", "actual rainfall", "rainfall"}
_LPA_LABELS = {"normal", "lpa", "long period average"}
_DEVIATION_LABELS = {"departure", "deviation", "departure from normal"}


class IMDScraper(AltDataScraper):
    """Scrapes IMD cumulative monsoon rainfall vs LPA."""

    SOURCE = "IMD"

    URL = "https://mausam.imd.gov.in/responsive/rainfallinformation.php"
    RELATED_TICKER = "RALLIS"

    @staticmethod
    def in_monsoon_season(ref_date: date) -> bool:
        """True when ``ref_date`` falls in the Jun-Sep monsoon window."""
        return ref_date.month in _MONSOON_MONTHS

    @staticmethod
    def parse_monsoon_html(html: str) -> dict:
        """
        Parse a label/value table into {cumulative_mm, lpa_mm, deviation_pct}.

        ``deviation_pct`` is taken from an explicit departure row when present,
        else computed from (cumulative - lpa) / lpa.
        """
        cumulative = lpa = 0.0
        deviation_explicit: float | None = None
        for cells in parse_table_rows(html):
            if len(cells) < 2:
                continue
            label = cells[0].lower().strip()
            value = to_float(cells[1])
            if label in _CUMULATIVE_LABELS:
                cumulative = value
            elif label in _LPA_LABELS:
                lpa = value
            elif label in _DEVIATION_LABELS:
                deviation_explicit = value

        if deviation_explicit is not None:
            deviation = deviation_explicit
        elif lpa:
            deviation = (cumulative - lpa) / lpa * 100.0
        else:
            deviation = 0.0
        return {
            "cumulative_mm": cumulative,
            "lpa_mm": lpa,
            "deviation_pct": round(deviation, 2),
        }

    async def fetch_monsoon_data(self) -> dict:
        """Fetch + parse cumulative monsoon rainfall ({} on error)."""
        html = await self._fetch_text(self.URL)
        if not html:
            return {}
        return self.parse_monsoon_html(html)

    async def run_weekly(self, ref_date: date | None = None) -> None:
        """Cron: Tuesday 10:00 IST — no-op outside Jun-Sep."""
        ref_date = ref_date or date.today()
        if not self.in_monsoon_season(ref_date):
            log.debug("IMD: %s outside monsoon season — skipping", ref_date)
            return
        data = await self.fetch_monsoon_data()
        if not data:
            return
        self._store_metric("monsoon_deviation_pct", data["deviation_pct"], data)
        if abs(data["deviation_pct"]) > _DEVIATION_THRESHOLD_PCT:
            self._emit("MONSOON", self.RELATED_TICKER, confidence=65.0)
