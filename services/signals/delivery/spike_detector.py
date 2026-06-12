"""
DeliverySpikeDetector — DELIVERY_SPIKE on post-Bhavcopy delivery accumulation.

Each evening (≈18:45 IST, after the Bhavcopy daily load) this compares every
top-200-liquid NSE stock's delivery percentage to its 30-day average. A stock
delivering ≥ 2× its usual share **and** trading ≥ 2× its usual volume is a read
on cash-market accumulation that pure options flow misses. The dual threshold
(delivery AND volume) filters out low-volume noise that can inflate the delivery
ratio on a quiet day.

Emits DELIVERY_SPIKE (tier_min=1 — a paid-tier signal, not founder-only). The
narrative is strictly descriptive — observed delivery %, volume, and ratio only,
no direction or advice (B-AI-1, B-AI-3). Only the derived FlowEvent leaves the
signals layer (B-DATA-1).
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


def _now_ist() -> datetime:
    return datetime.now(IST) if IST else datetime.utcnow()


# Top-200-liquid NSE F&O underlyings (curated from the NSE F&O permitted list;
# refreshed monthly). DELIVERY_SPIKE only ever runs on these — unlisted symbols
# are skipped entirely so the daily job stays bounded and noise-free.
TOP_200_LIQUID = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "SBIN", "AXISBANK",
    "BAJFINANCE", "HINDUNILVR", "LT", "KOTAKBANK", "ITC", "ASIANPAINT",
    "MARUTI", "SUNPHARMA", "TITAN", "WIPRO", "NTPC", "POWERGRID", "ULTRACEMCO",
    "BHARTIARTL", "HCLTECH", "TECHM", "TATAMOTORS", "TATASTEEL", "JSWSTEEL",
    "ADANIENT", "ADANIPORTS", "BAJAJFINSV", "NESTLEIND", "GRASIM", "CIPLA",
    "DRREDDY", "DIVISLAB", "EICHERMOT", "HEROMOTOCO", "BAJAJ-AUTO", "BPCL",
    "COALINDIA", "ONGC", "HINDALCO", "BRITANNIA", "INDUSINDBK", "SHRIRAMFIN",
    "APOLLOHOSP", "TATACONSUM", "HDFCLIFE", "SBILIFE", "M&M", "UPL",
    "PIDILITIND", "DABUR", "GODREJCP", "MARICO", "DLF", "GAIL", "SIEMENS",
    "PNB", "BANKBARODA", "CANBK", "VEDL", "JINDALSTEL", "SAIL", "NMDC",
    "AMBUJACEM", "ACC", "SHREECEM", "DMART", "PEL", "LUPIN", "AUROPHARMA",
    "BIOCON", "TORNTPHARM", "ZYDUSLIFE", "MOTHERSON", "BOSCHLTD", "TVSMOTOR",
    "ESCORTS", "BALKRISIND", "MRF", "PAGEIND", "HAVELLS", "VOLTAS", "BEL",
    "HAL", "BHEL", "IRCTC", "INDIGO", "NAUKRI", "PERSISTENT", "LTIM",
    "COFORGE", "MPHASIS", "PAYTM", "POLICYBZR", "ZOMATO", "NYKAA", "TRENT",
    "PFC", "RECLTD", "IOC", "PETRONET", "TATAPOWER", "ADANIGREEN",
    "JSWENERGY", "TORNTPOWER", "MUTHOOTFIN", "MANAPPURAM", "CHOLAFIN",
    "ICICIPRULI", "ICICIGI", "HDFCAMC", "BANDHANBNK", "IDFCFIRSTB", "FEDERALBNK",
]


class DeliverySpikeDetector:
    """Detects DELIVERY_SPIKE from the daily Bhavcopy delivery-percentage data."""

    DELIVERY_SPIKE_MULTIPLIER = 2.0  # delivery_pct must be > 2× its 30-day avg
    VOLUME_SPIKE_MULTIPLIER = 2.0    # volume must also be > 2× avg (kills low-vol noise)
    MIN_DELIVERY_PCT = 20.0          # ignore spikes that are still < 20% delivery

    def __init__(self, ch_client: object = None, kafka_producer: object = None) -> None:
        self._ch = ch_client
        self._kafka = kafka_producer

    # ── Daily run ────────────────────────────────────────────────────────────

    def run_post_bhavcopy(self) -> None:
        """Called ≈18:45 IST. Check every top-200 symbol against today's Bhavcopy."""
        for symbol in TOP_200_LIQUID:
            row = self._latest_bhavcopy(symbol)
            if row is None:
                continue  # trading halt / no data today
            self.check_delivery_spike(symbol, row)

    def check_delivery_spike(self, symbol: str, row: dict) -> None:
        """Apply the dual delivery+volume threshold and emit DELIVERY_SPIKE."""
        delivery_pct = float(row.get("delivery_pct", 0) or 0)
        delivery_30d_avg = float(row.get("delivery_30d_avg", 0) or 0)
        volume = float(row.get("volume", 0) or 0)

        if delivery_30d_avg <= 0:
            return  # not enough history
        if delivery_pct < self.MIN_DELIVERY_PCT:
            return  # too noisy to be meaningful

        volume_30d_avg = self._volume_avg_30d(symbol)
        if not volume_30d_avg or volume_30d_avg <= 0:
            return

        delivery_ratio = delivery_pct / delivery_30d_avg
        volume_ratio = volume / volume_30d_avg
        if (
            delivery_ratio < self.DELIVERY_SPIKE_MULTIPLIER
            or volume_ratio < self.VOLUME_SPIKE_MULTIPLIER
        ):
            return

        confidence = min(
            100, int((delivery_ratio / 2.0) * 55 + (volume_ratio / 2.0) * 10)
        )
        narrative = (
            f"{symbol} delivery: {delivery_pct:.1f}% "
            f"(30d avg: {delivery_30d_avg:.1f}%). "
            f"Volume: {volume / 1e6:.1f}M (avg: {volume_30d_avg / 1e6:.1f}M). "
            f"Ratio: {delivery_ratio:.1f}×."
        )
        self._emit(symbol, confidence, narrative, delivery_pct, volume)

    # ── ClickHouse reads (network-isolated) ──────────────────────────────────

    def _latest_bhavcopy(self, symbol: str) -> dict | None:
        """Today's equity Bhavcopy row for ``symbol`` (delivery_pct, avg, volume)."""
        if self._ch is None:
            return None
        try:
            result = self._ch.query(  # type: ignore[union-attr]
                """
                SELECT delivery_pct, delivery_30d_avg, volume
                FROM flow.bhavcopy_daily
                WHERE symbol = %(symbol)s AND instrument_type = 'EQ'
                ORDER BY date DESC
                LIMIT 1
                """,
                parameters={"symbol": symbol},
            )
            rows = result.result_rows
            if not rows:
                return None
            return {
                "delivery_pct": rows[0][0],
                "delivery_30d_avg": rows[0][1],
                "volume": rows[0][2],
            }
        except Exception as exc:
            log.warning("latest bhavcopy query failed for %s: %s", symbol, exc)
            return None

    def _volume_avg_30d(self, symbol: str) -> float | None:
        """30-day average traded volume for ``symbol`` from Bhavcopy."""
        if self._ch is None:
            return None
        try:
            result = self._ch.query(  # type: ignore[union-attr]
                """
                SELECT avg(volume)
                FROM flow.bhavcopy_daily
                WHERE symbol = %(symbol)s AND instrument_type = 'EQ'
                ORDER BY date DESC
                LIMIT 30
                """,
                parameters={"symbol": symbol},
            )
            rows = result.result_rows
            return float(rows[0][0]) if rows and rows[0][0] is not None else None
        except Exception as exc:
            log.warning("volume avg query failed for %s: %s", symbol, exc)
            return None

    # ── Emission ─────────────────────────────────────────────────────────────

    def _emit(
        self,
        symbol: str,
        confidence: int,
        narrative: str,
        delivery_pct: float,
        volume: float,
    ) -> dict:
        """Build a DELIVERY_SPIKE FlowEvent (tier_min=1) and publish to flow.events."""
        now = _now_ist()
        event = {
            "event_id": str(uuid.uuid4()),
            "timestamp_ms": int(now.timestamp() * 1000),
            "symbol": symbol,
            "underlying_index": symbol,
            "lot_size": 0,
            "expiry_series": "",
            "expiry_date": "",
            "strike": 0.0,
            "option_type": "",
            "is_index": False,
            "oi_change": 0,
            "oi_5d_avg": 0.0,
            "pcr": 0.0,
            "iv_rank": 0.0,
            "signal_type": "DELIVERY_SPIKE",
            "confidence": float(confidence),
            "india_vix": 0.0,
            "fii_net_today": 0.0,
            "max_pain": 0.0,
            "gex_total": 0.0,
            "days_to_expiry": 0,
            "notional_inr": 0.0,
            "narrative": narrative,
            "tier_min": 1,
        }
        self._publish(symbol, event)
        return event

    def _publish(self, symbol: str, event: dict) -> None:
        if self._kafka is None:
            log.debug("DeliverySpike (no kafka): %s conf=%.0f", symbol, event["confidence"])
            return
        try:
            self._kafka.send(  # type: ignore[union-attr]
                "flow.events", json.dumps(event).encode(), key=symbol.encode()
            )
        except Exception as exc:
            log.warning("Kafka publish DELIVERY_SPIKE failed: %s", exc)
