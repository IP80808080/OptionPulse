"""
BSEScraper — BSE insider-trading (SAST/PIT) disclosure scraper.

Pulls the BSE "Insider Trading / SAST" report HTML and extracts director /
promoter / KMP *buy* transactions. Only DERIVED signals (INSIDER_BUY) leave the
ingestion layer (B-DATA-1) — the raw HTML is never redistributed.

Parsing uses the stdlib ``html.parser`` (no BeautifulSoup dependency) so the CI
ingestion-test image stays minimal. The network fetch is isolated in
``get_insider_trades`` while the pure parse lives in ``parse_insider_html`` so it
can be unit-tested against a fixture with zero I/O.
"""

from __future__ import annotations

import logging
from datetime import date
from html.parser import HTMLParser

try:
    import aiohttp  # type: ignore[import]
except ImportError:
    aiohttp = None  # type: ignore[assignment]

log = logging.getLogger(__name__)

INSIDER_URL = (
    "https://www.bseindia.com/markets/equity/EQReports/InsDealingReport.html"
)

BROWSER_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.bseindia.com/",
}

# Insider categories that count as informed buyers.
BUY_CATEGORIES = {
    "DIRECTOR",
    "PROMOTER",
    "PROMOTERS",
    "PROMOTER GROUP",
    "CEO",
    "CFO",
    "KMP",
    "KEY MANAGERIAL PERSONNEL",
}

# Canonical column order BSE publishes in the insider-dealing table.
_COLUMNS = [
    "company",
    "insider_name",
    "category",
    "security_type",
    "quantity",
    "transaction_type",
    "price",
    "date",
]


class _InsiderTableParser(HTMLParser):
    """Collects rows of the first <table> whose header row mentions 'insider'."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []
        self._in_row = False
        self._in_cell = False
        self._cur_row: list[str] = []
        self._cur_cell: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "tr":
            self._in_row = True
            self._cur_row = []
        elif tag in ("td", "th") and self._in_row:
            self._in_cell = True
            self._cur_cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._in_cell:
            self._cur_row.append("".join(self._cur_cell).strip())
            self._in_cell = False
        elif tag == "tr" and self._in_row:
            if self._cur_row:
                self.rows.append(self._cur_row)
            self._in_row = False

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._cur_cell.append(data)


def _to_float(raw: str) -> float:
    cleaned = raw.replace(",", "").strip()
    try:
        return float(cleaned)
    except (ValueError, TypeError):
        return 0.0


class BSEScraper:
    """
    Scrapes BSE insider-trading disclosures.

    ``session`` is an optional aiohttp ClientSession (injected for tests/dry-run).
    """

    def __init__(self, session: object = None) -> None:
        self._session = session

    @staticmethod
    def parse_insider_html(html: str) -> list[dict]:
        """
        Parse the BSE insider-dealing HTML table into dict rows, filtered to
        director / promoter / KMP *buy* transactions only.
        """
        parser = _InsiderTableParser()
        parser.feed(html or "")

        deals: list[dict] = []
        for cells in parser.rows:
            if len(cells) < len(_COLUMNS):
                continue
            row = dict(zip(_COLUMNS, cells))
            category = row.get("category", "").upper().strip()
            txn = row.get("transaction_type", "").upper().strip()
            # Header rows carry no transaction type — skip them.
            if "BUY" not in txn and txn != "ACQUISITION":
                continue
            if not any(cat in category for cat in BUY_CATEGORIES):
                continue
            deals.append(
                {
                    "company": row.get("company", "").strip(),
                    "insider_name": row.get("insider_name", "").strip(),
                    "category": row.get("category", "").strip(),
                    "quantity": int(_to_float(row.get("quantity", "0"))),
                    "price": _to_float(row.get("price", "0")),
                    "transaction_type": row.get("transaction_type", "").strip(),
                    "date": row.get("date", "").strip(),
                }
            )
        return deals

    async def get_insider_trades(self, ref_date: date) -> list[dict]:
        """Fetch + parse insider trades for ``ref_date``. Returns [] on any error."""
        if not self._session and aiohttp is None:
            log.warning("BSEScraper: aiohttp unavailable — returning empty insider list")
            return []

        url = f"{INSIDER_URL}?Fdt={ref_date:%d/%m/%Y}&Tdt={ref_date:%d/%m/%Y}"
        session = self._session
        owns_session = False
        try:
            if session is None:
                session = aiohttp.ClientSession(headers=BROWSER_HEADERS)
                owns_session = True
            async with session.get(url) as resp:  # type: ignore[union-attr]
                if resp.status != 200:
                    log.error("BSE insider report HTTP %d", resp.status)
                    return []
                html = await resp.text()
            return self.parse_insider_html(html)
        except Exception as exc:
            log.error("BSEScraper.get_insider_trades failed: %s", exc)
            return []
        finally:
            if owns_session and session is not None:
                await session.close()  # type: ignore[union-attr]
