"""
GEMScraper — large government-tender awards mapped to listed companies.

The Government e-Marketplace (GeM) publishes awarded orders. A large
infrastructure award to a listed contractor is a concrete order-book event the
founder tracks against capex/infra names.

Emits TENDER_AWARD (tier_min=0) for awards above ₹100 Cr that map to a listed
entity. Related tickers: LT, NCC, IRCON, RITES, BEML.
"""

from __future__ import annotations

import logging

from . import AltDataScraper, to_float

log = logging.getLogger(__name__)

_MIN_TENDER_VALUE_CR = 100.0  # only awards > ₹100 Cr are material

# Awarded-company name → NSE symbol. Keys are lower-cased for matching.
_COMPANY_TO_SYMBOL = {
    "larsen & toubro": "LT",
    "larsen and toubro": "LT",
    "l&t": "LT",
    "lt": "LT",
    "ncc": "NCC",
    "ncc limited": "NCC",
    "ircon": "IRCON",
    "ircon international": "IRCON",
    "rites": "RITES",
    "rites limited": "RITES",
    "beml": "BEML",
    "beml limited": "BEML",
}


class GEMScraper(AltDataScraper):
    """Scrapes awarded GeM orders and maps them to listed NSE entities."""

    SOURCE = "GEM"

    BASE_URL = "https://mkp.gem.gov.in/api/v1/orders"

    @staticmethod
    def map_company_to_symbol(name: str) -> str | None:
        """Map an awarded-company name to its NSE symbol, or None if not listed."""
        key = (name or "").lower().strip()
        if key in _COMPANY_TO_SYMBOL:
            return _COMPANY_TO_SYMBOL[key]
        # Fall back to a containment match for decorated legal names.
        for company, symbol in _COMPANY_TO_SYMBOL.items():
            if len(company) > 3 and company in key:
                return symbol
        return None

    @classmethod
    def parse_orders(cls, payload: object) -> list[dict]:
        """
        Filter a GeM orders JSON payload to material awards mapped to a symbol.

        Returns [{company, symbol, value_cr}] for awarded orders > ₹100 Cr whose
        company maps to a listed NSE entity.
        """
        orders = payload
        if isinstance(payload, dict):
            orders = payload.get("orders", payload.get("data", []))
        if not isinstance(orders, list):
            return []

        tenders: list[dict] = []
        for order in orders:
            if not isinstance(order, dict):
                continue
            if str(order.get("status", "")).lower() != "awarded":
                continue
            value_cr = to_float(order.get("value_cr", order.get("value", 0)))
            if value_cr <= _MIN_TENDER_VALUE_CR:
                continue
            company = order.get("company", order.get("awarded_to", ""))
            symbol = cls.map_company_to_symbol(company)
            if symbol:
                tenders.append(
                    {"company": company, "symbol": symbol, "value_cr": value_cr}
                )
        return tenders

    async def fetch_tenders_awarded(self) -> list[dict]:
        """Fetch + filter awarded infrastructure tenders ([] on error)."""
        url = f"{self.BASE_URL}?status=awarded&category=infrastructure"
        payload = await self._fetch_json(url)
        if payload is None:
            return []
        return self.parse_orders(payload)

    async def run_weekly(self) -> None:  # Cron: Monday 09:00 IST
        for tender in await self.fetch_tenders_awarded():
            self._store_metric(
                "tender_value_cr", tender["value_cr"], tender
            )
            self._emit(
                "TENDER_AWARD",
                tender["symbol"],
                confidence=55.0,
                notional_inr=tender["value_cr"] * 1e7,  # ₹1 Cr = 1e7 rupees
            )
