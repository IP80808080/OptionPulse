"""
Alternative-data scrapers — founder-only (Tier 0) macro/sentiment context.

Five sources no mainstream Indian trading platform surfaces:

    POSOCO        daily power generation     → POWER_HIGH / POWER_LOW
    IMD           monsoon rainfall vs LPA     → MONSOON (Jun-Sep only)
    MarineTraffic port vessel traffic         → PORT_TRAFFIC
    NPCI          monthly UPI volume          → FINTECH_SENTIMENT
    GEM           government tender awards     → TENDER_AWARD

Every signal is ``tier_min=0`` — these are personal god-mode macro proxies, never
sold to public tiers. Only DERIVED signals (FlowEvent dicts) and aggregated
metrics leave the ingestion layer (B-DATA-1); raw scraped HTML/JSON never
crosses out. Parsing uses the stdlib ``html.parser`` (no BeautifulSoup) so the CI
ingestion-test image stays minimal — matching ``bse_scraper``.

``AltDataScraper`` is the shared base: it owns the ClickHouse metric write, the
``flow.events`` publish, and the FlowEvent builder, so each source module only
implements its fetch + parse + classify logic.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime
from html.parser import HTMLParser

try:
    from zoneinfo import ZoneInfo  # type: ignore[import]
except ImportError:  # pragma: no cover - py<3.9 fallback
    try:
        from backports.zoneinfo import ZoneInfo  # type: ignore[import,no-redef]
    except ImportError:
        ZoneInfo = None  # type: ignore[assignment]

try:
    import aiohttp  # type: ignore[import]
except ImportError:
    aiohttp = None  # type: ignore[assignment]

log = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata") if ZoneInfo else None

# Index symbols mirror NSEDataHub so downstream consumers treat events uniformly.
INDEX_SYMBOLS = {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"}

BROWSER_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/json",
    "Accept-Language": "en-US,en;q=0.9",
}


def _now_ist() -> datetime:
    return datetime.now(IST) if IST else datetime.utcnow()


def to_float(raw: object) -> float:
    """Parse an Indian-format numeric string ('1,00,000') to float; 0.0 on error."""
    try:
        return float(str(raw).replace(",", "").replace("%", "").strip())
    except (ValueError, TypeError):
        return 0.0


class TableParser(HTMLParser):
    """Collects every <table> row as a list of stripped cell strings (stdlib only)."""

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


def parse_table_rows(html: str) -> list[list[str]]:
    """Return every table row's cells from ``html`` (empty list on falsy input)."""
    parser = TableParser()
    parser.feed(html or "")
    return parser.rows


def build_flow_event(
    signal_type: str,
    underlying_index: str,
    confidence: float,
    *,
    tier_min: int = 0,
    notional_inr: float = 0.0,
    symbol: str = "",
) -> dict:
    """Build a FlowEvent dict matching proto ``flow.FlowEvent`` (see NSEDataHub._emit)."""
    now = _now_ist()
    return {
        "event_id": str(uuid.uuid4()),
        "timestamp_ms": int(now.timestamp() * 1000),
        "symbol": symbol or underlying_index,
        "underlying_index": underlying_index,
        "lot_size": 0,
        "expiry_series": "",
        "expiry_date": "",
        "strike": 0.0,
        "option_type": "",
        "is_index": underlying_index in INDEX_SYMBOLS,
        "oi_change": 0,
        "oi_5d_avg": 0.0,
        "pcr": 0.0,
        "iv_rank": 0.0,
        "signal_type": signal_type,
        "confidence": confidence,
        "india_vix": 0.0,
        "fii_net_today": 0.0,
        "max_pain": 0.0,
        "gex_total": 0.0,
        "days_to_expiry": 0,
        "notional_inr": notional_inr,
        "narrative": "",
        "tier_min": tier_min,
    }


class AltDataScraper:
    """
    Shared base for the five alternative-data scrapers.

    Every collaborator is optional so a scraper can be constructed in tests with
    mocks and run in dry-run without ClickHouse / Redpanda.
    """

    #: ClickHouse source tag (overridden per subclass: POSOCO, IMD, ...).
    SOURCE = "ALT"

    def __init__(
        self,
        session: object = None,
        ch_client: object = None,
        kafka_producer: object = None,
    ) -> None:
        self._session = session
        self._ch = ch_client
        self._kafka = kafka_producer

    # ── Network (isolated so pure parse/classify stays I/O-free) ─────────────

    async def _fetch_text(self, url: str) -> str:
        """GET ``url`` and return the body text. Returns '' on any error."""
        if not self._session and aiohttp is None:
            log.warning("%s: aiohttp unavailable — skipping fetch", self.SOURCE)
            return ""
        session = self._session
        owns = False
        try:
            if session is None:
                session = aiohttp.ClientSession(headers=BROWSER_HEADERS)
                owns = True
            async with session.get(url) as resp:  # type: ignore[union-attr]
                if resp.status != 200:
                    log.error("%s HTTP %d for %s", self.SOURCE, resp.status, url)
                    return ""
                return await resp.text()
        except Exception as exc:
            log.error("%s fetch failed: %s", self.SOURCE, exc)
            return ""
        finally:
            if owns and session is not None:
                await session.close()  # type: ignore[union-attr]

    async def _fetch_json(self, url: str) -> object:
        """GET ``url`` and return parsed JSON. Returns None on any error."""
        text = await self._fetch_text(url)
        if not text:
            return None
        try:
            return json.loads(text)
        except (ValueError, TypeError) as exc:
            log.error("%s JSON decode failed: %s", self.SOURCE, exc)
            return None

    # ── ClickHouse rolling average (overridable / network-isolated) ──────────

    def _rolling_avg(self, metric_name: str, days: int) -> float | None:
        """Average of ``metric_value`` for this source+metric over the last N rows."""
        if self._ch is None:
            return None
        try:
            result = self._ch.query(  # type: ignore[union-attr]
                """
                SELECT avg(metric_value)
                FROM flow.alternative_data
                WHERE source = %(source)s AND metric_name = %(metric)s
                ORDER BY date DESC
                LIMIT %(days)s
                """,
                parameters={"source": self.SOURCE, "metric": metric_name, "days": days},
            )
            rows = result.result_rows
            return float(rows[0][0]) if rows and rows[0][0] is not None else None
        except Exception as exc:
            log.warning("%s rolling avg query failed: %s", self.SOURCE, exc)
            return None

    # ── Persistence + emission ───────────────────────────────────────────────

    def _store_metric(
        self, metric_name: str, metric_value: float, metadata: dict | None = None
    ) -> None:
        """Insert one row into flow.alternative_data (date, source, metric, value, json)."""
        if self._ch is None:
            return
        try:
            self._ch.insert(  # type: ignore[union-attr]
                "flow.alternative_data",
                [[
                    str(_now_ist().date()),
                    self.SOURCE,
                    metric_name,
                    float(metric_value),
                    json.dumps(metadata or {}),
                ]],
            )
        except Exception as exc:
            log.warning("%s ClickHouse insert failed: %s", self.SOURCE, exc)

    def _emit(
        self,
        signal_type: str,
        underlying_index: str,
        confidence: float,
        *,
        notional_inr: float = 0.0,
    ) -> dict:
        """Build a tier_min=0 FlowEvent and publish it to flow.events."""
        event = build_flow_event(
            signal_type,
            underlying_index,
            confidence,
            tier_min=0,
            notional_inr=notional_inr,
        )
        self._publish(event)
        return event

    def _publish(self, event: dict) -> None:
        if self._kafka is None:
            log.debug(
                "%s (no kafka): %s %s conf=%.0f",
                self.SOURCE, event["signal_type"], event["underlying_index"],
                event["confidence"],
            )
            return
        try:
            payload = json.dumps(event).encode()
            key = event["symbol"].encode()
            self._kafka.send("flow.events", payload, key=key)  # type: ignore[union-attr]
        except Exception as exc:
            log.error("%s Kafka send failed: %s", self.SOURCE, exc)
