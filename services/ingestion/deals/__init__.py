"""
Bulk/Block deal monitors — live block-window capture + post-market bulk ingest.

Two collaborators share this package:

    BlockDealMonitor   polls the NSE block-deal window (08:45-09:00 IST) every
                       minute and emits BLOCK_DEAL (tier_min=0) on > 5× daily-avg
                       notional, deduplicated by deal hash.
    BulkDealIngestor   ingests NSE + BSE bulk-deal CSVs post-market (17:30 IST),
                       collapses cross-exchange duplicates, and emits BULK_DEAL
                       (tier_min=1) on > 0.5%-of-equity prints.

Compliance: only DERIVED FlowEvent signals leave the ingestion layer (B-DATA-1);
the raw block/bulk feeds never cross out. Narratives are strictly descriptive —
observed quantity/price/notional only, no direction or advice (B-AI-1, B-AI-3).

``DealStream`` is the shared base: it owns the ClickHouse 5-day average query, the
flow.alternative_data write, the FlowEvent builder (byte-for-byte the
``nse_hub._emit`` shape, plus a descriptive narrative), and the flow.events
publish.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime

try:
    from zoneinfo import ZoneInfo  # type: ignore[import]
except ImportError:  # pragma: no cover - py<3.9 fallback
    try:
        from backports.zoneinfo import ZoneInfo  # type: ignore[import,no-redef]
    except ImportError:
        ZoneInfo = None  # type: ignore[assignment]

log = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata") if ZoneInfo else None

INDEX_SYMBOLS = {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"}


def _now_ist() -> datetime:
    return datetime.now(IST) if IST else datetime.utcnow()


def build_flow_event(
    signal_type: str,
    symbol: str,
    confidence: float,
    *,
    tier_min: int,
    notional_inr: float = 0.0,
    narrative: str = "",
) -> dict:
    """Build a FlowEvent dict matching proto ``flow.FlowEvent`` (see NSEDataHub._emit)."""
    now = _now_ist()
    return {
        "event_id": str(uuid.uuid4()),
        "timestamp_ms": int(now.timestamp() * 1000),
        "symbol": symbol,
        "underlying_index": symbol,
        "lot_size": 0,
        "expiry_series": "",
        "expiry_date": "",
        "strike": 0.0,
        "option_type": "",
        "is_index": symbol in INDEX_SYMBOLS,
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
        "narrative": narrative,
        "tier_min": tier_min,
    }


class DealStream:
    """
    Shared base for the block + bulk deal streams.

    Every collaborator is optional so a stream can be constructed in tests with
    mocks and run in dry-run without ClickHouse / Redpanda.
    """

    def __init__(
        self,
        ch_client: object = None,
        kafka_producer: object = None,
    ) -> None:
        self._ch = ch_client
        self._kafka = kafka_producer

    # ── ClickHouse 5-day average daily notional (network-isolated) ───────────

    def _avg_daily_notional(self, symbol: str) -> float | None:
        """5-day average daily traded notional (INR) for ``symbol`` from Bhavcopy."""
        if self._ch is None:
            return None
        try:
            result = self._ch.query(  # type: ignore[union-attr]
                """
                SELECT avg(traded_value_lakh) * 100000
                FROM flow.bhavcopy_daily
                WHERE symbol = %(symbol)s AND instrument_type = 'EQ'
                ORDER BY date DESC
                LIMIT 5
                """,
                parameters={"symbol": symbol},
            )
            rows = result.result_rows
            return float(rows[0][0]) if rows and rows[0][0] is not None else None
        except Exception as exc:
            log.warning("avg daily notional query failed for %s: %s", symbol, exc)
            return None

    # ── Persistence + emission ───────────────────────────────────────────────

    def _store_alt_data(self, source: str, metric_value: float, deal: dict) -> None:
        """Insert one row into flow.alternative_data (date, source, symbol, value, json)."""
        if self._ch is None:
            return
        try:
            self._ch.insert(  # type: ignore[union-attr]
                "flow.alternative_data",
                [[
                    str(_now_ist().date()),
                    source,
                    deal.get("symbol", ""),
                    float(metric_value),
                    json.dumps(deal),
                ]],
            )
        except Exception as exc:
            log.warning("%s ClickHouse insert failed: %s", source, exc)

    def _emit(
        self,
        signal_type: str,
        symbol: str,
        confidence: float,
        *,
        tier_min: int,
        notional_inr: float = 0.0,
        narrative: str = "",
    ) -> dict:
        event = build_flow_event(
            signal_type,
            symbol,
            confidence,
            tier_min=tier_min,
            notional_inr=notional_inr,
            narrative=narrative,
        )
        self._publish(event)
        return event

    def _publish(self, event: dict) -> None:
        if self._kafka is None:
            log.debug(
                "DealStream (no kafka): %s %s conf=%.0f",
                event["signal_type"], event["symbol"], event["confidence"],
            )
            return
        try:
            payload = json.dumps(event).encode()
            key = event["symbol"].encode()
            self._kafka.send("flow.events", payload, key=key)  # type: ignore[union-attr]
        except Exception as exc:
            log.error("DealStream Kafka send failed: %s", exc)
