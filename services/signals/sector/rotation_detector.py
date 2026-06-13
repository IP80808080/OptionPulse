"""
SectorRotationDetector — SECTOR_ROTATION from daily FII flow across sectors.

After the NSE hub posts its 16:30 IST FII/DII update, this aggregates
stock-level FII net flow for the top-100 F&O underlyings into 8 sector
buckets (BFSI, IT, PHARMA, AUTO, METAL, INFRA, ENERGY, FMCG). When FII is
simultaneously *selling* one sector and *buying* another — each beyond
₹500Cr — it emits one SECTOR_ROTATION event per sell/buy pair. This is the
macro rotation institutional desks track but retail platforms never surface.

Emits SECTOR_ROTATION (tier_min=0 — founder-only macro intelligence). The
narrative is strictly descriptive — observed sector net flows in crore only,
no direction or advice (B-AI-1, B-AI-3). Only the derived FlowEvent leaves the
signals layer; raw FII rows never cross the boundary (B-DATA-1).
"""

from __future__ import annotations

import json
import logging
import uuid
from collections import defaultdict
from datetime import datetime
from pathlib import Path

try:
    from zoneinfo import ZoneInfo  # type: ignore[import]
except ImportError:  # pragma: no cover - py<3.9 fallback
    try:
        from backports.zoneinfo import ZoneInfo  # type: ignore[import,no-redef]
    except ImportError:
        ZoneInfo = None  # type: ignore[assignment]

log = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata") if ZoneInfo else None

_SECTOR_MAP_FILE = Path(__file__).parents[3] / "config" / "sector_map.yml"

# Built-in fallback so the detector is self-contained when PyYAML or the
# config file is unavailable (e.g. minimal CI image). The yml in config/ is
# the full 100-stock source of truth; this covers the core large-caps only.
_DEFAULT_SECTOR_MAP: dict[str, str] = {
    "HDFCBANK": "BFSI", "ICICIBANK": "BFSI", "SBIN": "BFSI", "AXISBANK": "BFSI",
    "KOTAKBANK": "BFSI", "BAJFINANCE": "BFSI", "HDFCAMC": "BFSI",
    "TCS": "IT", "INFY": "IT", "WIPRO": "IT", "HCLTECH": "IT", "TECHM": "IT",
    "SUNPHARMA": "PHARMA", "DRREDDY": "PHARMA", "CIPLA": "PHARMA", "DIVISLAB": "PHARMA",
    "MARUTI": "AUTO", "TATAMOTORS": "AUTO", "M&M": "AUTO", "BAJAJ-AUTO": "AUTO",
    "TATASTEEL": "METAL", "JSWSTEEL": "METAL", "HINDALCO": "METAL", "VEDL": "METAL",
    "LT": "INFRA", "ULTRACEMCO": "INFRA",
    "NTPC": "ENERGY", "POWERGRID": "ENERGY", "ONGC": "ENERGY", "RELIANCE": "ENERGY",
    "HINDUNILVR": "FMCG", "ITC": "FMCG", "NESTLEIND": "FMCG", "DABUR": "FMCG",
}


def _now_ist() -> datetime:
    return datetime.now(IST) if IST else datetime.utcnow()


def _load_sector_map() -> dict[str, str]:
    """Load the symbol→sector map from config, falling back to the built-in."""
    if not _SECTOR_MAP_FILE.exists():
        return dict(_DEFAULT_SECTOR_MAP)
    try:
        import yaml  # optional dep; only needed at config-load time

        raw = yaml.safe_load(_SECTOR_MAP_FILE.read_text()) or {}
    except Exception as exc:  # missing PyYAML / malformed file
        log.warning("sector_map.yml load failed (%s); using built-in map", exc)
        return dict(_DEFAULT_SECTOR_MAP)
    parsed = {
        str(sym).upper(): str(sector).upper()
        for sym, sector in raw.items()
        if isinstance(sector, str)
    }
    return parsed or dict(_DEFAULT_SECTOR_MAP)


class SectorRotationDetector:
    """Detects SECTOR_ROTATION from daily stock-level FII net flow."""

    ROTATION_THRESHOLD_CRORE = 500.0  # FII must sell A and buy B each beyond this

    def __init__(self, ch_client: object = None, kafka_producer: object = None) -> None:
        self._ch = ch_client
        self._kafka = kafka_producer
        self.sector_map = _load_sector_map()

    # ── Daily run ────────────────────────────────────────────────────────────

    def run_post_fii_update(self) -> None:
        """Called by the NSE hub after the 16:30 IST FII/DII update."""
        today_fii = self._fii_by_stock_today()
        if not today_fii:
            return  # no stock-level FII data today (holiday / feed gap)
        sector_fii = self.aggregate_by_sector(today_fii)
        self.detect_rotation(sector_fii)

    def aggregate_by_sector(self, stock_fii: list[dict]) -> dict[str, float]:
        """Sum each stock's FII net into its sector bucket (crore INR)."""
        sector_net: dict[str, float] = defaultdict(float)
        for row in stock_fii:
            symbol = str(row.get("symbol", "")).upper()
            sector = self.sector_map.get(symbol)
            if sector is None:
                continue  # unmapped symbol — outside the top-100 universe
            sector_net[sector] += float(row.get("fii_net", 0) or 0)
        return dict(sector_net)

    def detect_rotation(self, sector_fii: dict[str, float]) -> None:
        """Emit SECTOR_ROTATION for every (sold sector, bought sector) pair."""
        thr = self.ROTATION_THRESHOLD_CRORE
        selling = [(s, v) for s, v in sector_fii.items() if v < -thr]
        buying = [(s, v) for s, v in sector_fii.items() if v > thr]
        for sell_sector, sell_val in selling:
            for buy_sector, buy_val in buying:
                net_rotation = (abs(sell_val) + buy_val) / 2.0
                confidence = min(100, int(net_rotation / thr * 55))
                narrative = (
                    f"FII selling {sell_sector} ₹{abs(sell_val):,.0f}Cr, "
                    f"buying {buy_sector} ₹{buy_val:,.0f}Cr. "
                    f"Net rotation: ₹{net_rotation:,.0f}Cr."
                )
                self._emit(sell_sector, buy_sector, confidence, narrative)

    # ── ClickHouse reads (network-isolated) ──────────────────────────────────

    def _fii_by_stock_today(self) -> list[dict]:
        """Today's stock-level FII net flow (crore INR) from ClickHouse."""
        if self._ch is None:
            return []
        try:
            result = self._ch.query(  # type: ignore[union-attr]
                """
                SELECT symbol, fii_net_value
                FROM flow.fii_dii_daily
                WHERE date = today() AND symbol != ''
                """,
            )
            return [
                {"symbol": r[0], "fii_net": r[1]} for r in result.result_rows
            ]
        except Exception as exc:
            log.warning("stock-level FII query failed: %s", exc)
            return []

    # ── Emission ─────────────────────────────────────────────────────────────

    def _emit(
        self,
        sell_sector: str,
        buy_sector: str,
        confidence: int,
        narrative: str,
    ) -> dict:
        """Build a SECTOR_ROTATION FlowEvent (tier_min=0) and publish it."""
        now = _now_ist()
        symbol = f"{sell_sector}->{buy_sector}"
        event = {
            "event_id": str(uuid.uuid4()),
            "timestamp_ms": int(now.timestamp() * 1000),
            "symbol": symbol,
            "underlying_index": "",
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
            "signal_type": "SECTOR_ROTATION",
            "confidence": float(confidence),
            "india_vix": 0.0,
            "fii_net_today": 0.0,
            "max_pain": 0.0,
            "gex_total": 0.0,
            "days_to_expiry": 0,
            "notional_inr": 0.0,
            "narrative": narrative,
            "tier_min": 0,
        }
        self._publish(symbol, event)
        return event

    def _publish(self, key: str, event: dict) -> None:
        if self._kafka is None:
            log.debug(
                "SectorRotation (no kafka): %s conf=%.0f", key, event["confidence"]
            )
            return
        try:
            self._kafka.send(  # type: ignore[union-attr]
                "flow.events", json.dumps(event).encode(), key=key.encode()
            )
        except Exception as exc:
            log.warning("Kafka publish SECTOR_ROTATION failed: %s", exc)
