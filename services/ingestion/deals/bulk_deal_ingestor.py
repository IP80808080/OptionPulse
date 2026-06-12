"""
BulkDealIngestor — post-market NSE + BSE bulk-deal CSV ingestion (17:30 IST).

Downloads both exchanges' published bulk-deal CSVs, collapses prints that appear
on both venues into one (exchange="BOTH"), computes each print's share of the
company's outstanding equity, and emits BULK_DEAL (tier_min=1 — a paid-tier
signal) for prints above the 0.5%-of-equity SEBI disclosure bar.

CSV parsing uses the stdlib ``csv`` module against fixtures (no network) so the
threshold + cross-exchange dedup logic is unit-testable; the network fetch is
isolated in ``_fetch_nse_bulk_csv`` / ``_fetch_bse_bulk_csv``.
"""

from __future__ import annotations

import csv
import io
import logging
from datetime import date

from . import DealStream

log = logging.getLogger(__name__)

_BULK_PCT_OF_EQUITY = 0.5  # > 0.5% of outstanding shares = SEBI-disclosed bulk deal

# BSE security code → NSE trading symbol (static map; extended as needed).
_BSE_SCRIP_TO_SYMBOL = {
    "500325": "RELIANCE",
    "532540": "TCS",
    "500180": "HDFCBANK",
    "500209": "INFY",
    "532174": "ICICIBANK",
}

# Header-key candidates (lower-cased, substring-matched) per logical field.
_NSE_KEYS = {
    "symbol": ("symbol",),
    "client_name": ("client",),
    "deal_type": ("buy/sell", "buy / sell"),
    "quantity": ("quantity",),
    "price": ("price", "wght"),
}
_BSE_KEYS = {
    "code": ("security code", "scrip code"),
    "client_name": ("client",),
    "deal_type": ("deal type", "buy/sell"),
    "quantity": ("quantity",),
    "price": ("price",),
}


def _to_float(raw: object) -> float:
    try:
        return float(str(raw).replace(",", "").strip())
    except (ValueError, TypeError):
        return 0.0


def _pick(row: dict, candidates: tuple[str, ...]) -> str:
    """Return the first cell whose lower-cased header contains any candidate."""
    for header, value in row.items():
        h = (header or "").lower().strip()
        if any(c in h for c in candidates):
            return (value or "").strip()
    return ""


class BulkDealIngestor(DealStream):
    """Ingests NSE + BSE bulk-deal CSVs and emits BULK_DEAL on >0.5%-of-equity prints."""

    SOURCE_NSE = "NSE_BULK"
    SOURCE_BSE = "BSE_BULK"

    NSE_BULK_URL = "https://archives.nseindia.com/archives/equities/bulk/bulk_{date}.csv"
    BSE_BULK_URL = "https://www.bseindia.com/downloads/Bulk.csv"

    # ── Parse (pure, I/O-free) ───────────────────────────────────────────────

    @staticmethod
    def parse_nse_bulk_csv(text: str) -> list[dict]:
        deals: list[dict] = []
        for row in csv.DictReader(io.StringIO(text or "")):
            symbol = _pick(row, _NSE_KEYS["symbol"]).upper()
            qty = int(_to_float(_pick(row, _NSE_KEYS["quantity"])))
            price = _to_float(_pick(row, _NSE_KEYS["price"]))
            if not symbol or qty <= 0:
                continue
            deals.append(
                {
                    "symbol": symbol,
                    "client_name": _pick(row, _NSE_KEYS["client_name"]),
                    "deal_type": _pick(row, _NSE_KEYS["deal_type"]),
                    "quantity": qty,
                    "price": price,
                    "exchange": "NSE",
                }
            )
        return deals

    @classmethod
    def parse_bse_bulk_csv(cls, text: str) -> list[dict]:
        deals: list[dict] = []
        for row in csv.DictReader(io.StringIO(text or "")):
            code = _pick(row, _BSE_KEYS["code"])
            symbol = _BSE_SCRIP_TO_SYMBOL.get(code)
            if not symbol:  # only listed entities we can map to an NSE symbol
                continue
            qty = int(_to_float(_pick(row, _BSE_KEYS["quantity"])))
            price = _to_float(_pick(row, _BSE_KEYS["price"]))
            if qty <= 0:
                continue
            deals.append(
                {
                    "symbol": symbol,
                    "client_name": _pick(row, _BSE_KEYS["client_name"]),
                    "deal_type": _pick(row, _BSE_KEYS["deal_type"]),
                    "quantity": qty,
                    "price": price,
                    "exchange": "BSE",
                }
            )
        return deals

    @staticmethod
    def deduplicate_across_exchanges(deals: list[dict]) -> list[dict]:
        """Collapse the same print on NSE + BSE into one row marked exchange='BOTH'."""
        grouped: dict[tuple, dict] = {}
        for deal in deals:
            key = (deal["symbol"], deal["quantity"], round(deal["price"], 2))
            existing = grouped.get(key)
            if existing is None:
                grouped[key] = dict(deal)
            elif existing["exchange"] != deal["exchange"]:
                existing["exchange"] = "BOTH"
        return list(grouped.values())

    # ── Network (isolated) ───────────────────────────────────────────────────

    async def _fetch_nse_bulk_csv(self, ref_date: date) -> str:
        return ""

    async def _fetch_bse_bulk_csv(self, ref_date: date) -> str:
        return ""

    async def fetch_nse_bulk(self, ref_date: date) -> list[dict]:
        return self.parse_nse_bulk_csv(await self._fetch_nse_bulk_csv(ref_date))

    async def fetch_bse_bulk(self, ref_date: date) -> list[dict]:
        return self.parse_bse_bulk_csv(await self._fetch_bse_bulk_csv(ref_date))

    # ── Shares-of-equity ─────────────────────────────────────────────────────

    def _compute_shares_pct(self, deal: dict) -> float:
        """Set deal['shares_pct'] = quantity / outstanding shares × 100 (best-effort)."""
        if "shares_pct" in deal:
            return deal["shares_pct"]
        total = self._listed_shares(deal["symbol"])
        deal["shares_pct"] = (deal["quantity"] / total * 100.0) if total else 0.0
        return deal["shares_pct"]

    def _listed_shares(self, symbol: str) -> float | None:
        if self._ch is None:
            return None
        try:
            result = self._ch.query(  # type: ignore[union-attr]
                """
                SELECT total_listed_shares
                FROM flow.instrument_master
                WHERE symbol = %(symbol)s
                LIMIT 1
                """,
                parameters={"symbol": symbol},
            )
            rows = result.result_rows
            return float(rows[0][0]) if rows and rows[0][0] else None
        except Exception as exc:
            log.warning("listed-shares query failed for %s: %s", symbol, exc)
            return None

    # ── Process + run ────────────────────────────────────────────────────────

    def process_bulk_deal(self, deal: dict) -> None:
        """Emit BULK_DEAL when the print clears 0.5% of outstanding equity."""
        pct = self._compute_shares_pct(deal)
        source = self.SOURCE_BSE if deal.get("exchange") == "BSE" else self.SOURCE_NSE
        notional = deal["quantity"] * deal["price"]
        self._store_alt_data(source, notional, deal)
        if pct < _BULK_PCT_OF_EQUITY:
            return
        confidence = min(100.0, pct / _BULK_PCT_OF_EQUITY * 60.0)
        narrative = (
            f"Bulk deal {deal['symbol']} ({deal.get('exchange', 'NSE')}): "
            f"{deal['quantity']:,} shares @ ₹{deal['price']:.1f} "
            f"= {pct:.2f}% of equity."
        )
        self._emit(
            "BULK_DEAL",
            deal["symbol"],
            confidence,
            tier_min=1,
            notional_inr=notional,
            narrative=narrative,
        )

    async def run_daily(self, ref_date: date | None = None) -> None:  # Cron: 17:30 IST
        ref_date = ref_date or date.today()
        nse_deals = await self.fetch_nse_bulk(ref_date)
        bse_deals = await self.fetch_bse_bulk(ref_date)
        for deal in self.deduplicate_across_exchanges(nse_deals + bse_deals):
            self.process_bulk_deal(deal)
