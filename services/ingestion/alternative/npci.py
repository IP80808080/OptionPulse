"""
NPCIScraper — monthly UPI transaction volume as a fintech-adoption proxy.

NPCI publishes monthly UPI volume and value. Accelerating month-on-month growth
is a read on payments/fintech adoption, which the founder maps onto fintech
names.

Emits FINTECH_SENTIMENT (tier_min=0). Related tickers: PAYTM, POLICYBZR, FSN.
"""

from __future__ import annotations

import logging

from . import AltDataScraper, parse_table_rows, to_float

log = logging.getLogger(__name__)

_MOM_GROWTH_THRESHOLD_PCT = 20.0  # >20% MoM volume growth fires the signal

# Header keywords that identify the volume / value columns.
_VOLUME_KEYS = {"volume", "transactions", "no. of transactions", "count"}
_VALUE_KEYS = {"value", "amount"}


class NPCIScraper(AltDataScraper):
    """Scrapes the NPCI monthly UPI statistics table."""

    SOURCE = "NPCI"

    URL = (
        "https://www.npci.org.in/what-we-do/upi/upi-one-world/product-statistics"
    )
    RELATED_TICKER = "PAYTM"

    @staticmethod
    def parse_upi_html(html: str) -> dict:
        """
        Parse the latest UPI stats row into
        {month, transactions_count_cr, value_lakh_cr}.

        The header row maps column positions; the first data row is the latest
        month (NPCI lists newest first).
        """
        rows = parse_table_rows(html)
        if len(rows) < 2:
            return {}

        header = [h.lower().strip() for h in rows[0]]
        vol_idx = next(
            (i for i, h in enumerate(header) if any(k in h for k in _VOLUME_KEYS)), 1
        )
        val_idx = next(
            (i for i, h in enumerate(header) if any(k in h for k in _VALUE_KEYS)), 2
        )

        latest = rows[1]
        if len(latest) <= max(vol_idx, val_idx):
            return {}
        return {
            "month": latest[0].strip(),
            "transactions_count_cr": to_float(latest[vol_idx]),
            "value_lakh_cr": to_float(latest[val_idx]),
        }

    async def fetch_upi_stats(self) -> dict:
        """Fetch + parse the latest monthly UPI stats ({} on error)."""
        html = await self._fetch_text(self.URL)
        if not html:
            return {}
        return self.parse_upi_html(html)

    async def run_monthly(self) -> None:  # Cron: 2nd of each month, 10:00 IST
        data = await self.fetch_upi_stats()
        if not data:
            return
        volume = data["transactions_count_cr"]
        self._store_metric("upi_volume_cr", volume, data)
        avg = self._rolling_avg("upi_volume_cr", 3)
        if avg and (volume - avg) / avg * 100.0 > _MOM_GROWTH_THRESHOLD_PCT:
            self._emit("FINTECH_SENTIMENT", self.RELATED_TICKER, confidence=55.0)
