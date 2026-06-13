"""
IndianContextEnricher — attaches 14 Indian-market context fields to every
classified FlowEvent before it routes to delivery (P2.1).

This is the ITER-002 replacement for the ITER-001 US `Enricher` (IV/earnings/
Form4). It reads only DERIVED state already inside our own stores — Valkey live
keys (`live:vix`, `live:spot:NIFTY`, `live:pcr:{idx}`, `live:fii_net:today`,
written by the NSE hub) and ClickHouse history tables — so enrichment never
touches a broker feed or redistributes raw market data (B-DATA-1).

Every sub-enricher runs concurrently under one `asyncio.gather(..., return_
exceptions=True)`: a slow or failing field can never block delivery, and a
field that raises degrades to its neutral default rather than dropping the whole
event (B-AI-2 in spirit). The enricher adds context only — it writes no
narrative and makes no directive claim (B-AI-1 is enforced later, at the
narrative + advice-filter layer).
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import logging
from dataclasses import dataclass

from services.signals.sector.rotation_detector import _load_sector_map

log = logging.getLogger(__name__)

# symbol → sector, shared source of truth with the SECTOR_ROTATION detector.
SECTOR_MAP = _load_sector_map()


@dataclass
class EnrichedEvent:
    """A FlowEvent plus its 14 Indian context fields. Always fully populated."""

    base: dict
    india_vix_at_signal: float | None = None
    nifty_level_at_signal: float | None = None
    pcr_at_signal: float | None = None
    fii_net_today: float | None = None
    max_pain_at_signal: float | None = None
    iv_rank_at_signal: float | None = None
    earnings_proximity_days: int | None = None
    insider_activity_30d: str = "[]"
    sector_fii_net_today: float | None = None
    delivery_pct_30d_avg: float | None = None
    youtube_mentions_7d: int = 0
    bulk_block_7d: str = "[]"
    historical_pattern: str = "[]"

    def to_dict(self) -> dict:
        """Flatten: every base FlowEvent field plus every context field."""
        ctx = {k: v for k, v in dataclasses.asdict(self).items() if k != "base"}
        return {**self.base, **ctx}


class IndianContextEnricher:
    """Enriches a classified FlowEvent dict with 14 parallel context fields."""

    def __init__(
        self,
        nse_adapter: object = None,
        ch_client: object = None,
        valkey: object = None,
    ) -> None:
        self._nse = nse_adapter
        self._ch = ch_client
        self._valkey = valkey

    # ── Orchestration ────────────────────────────────────────────────────────

    async def enrich(self, event: dict) -> EnrichedEvent:
        """Run all sub-enrichers in parallel; never let one failure block the rest."""
        results = await asyncio.gather(
            self.get_vix_and_spot(event),
            self.get_fii_net(event),
            self.get_max_pain(event),
            self.get_iv_rank(event),
            self.get_earnings_proximity(event),
            self.get_insider_activity(event),
            self.get_sector_fii_net(event),
            self.get_delivery_avg(event),
            self.get_youtube_mentions(event),
            self.get_bulk_block_7d(event),
            self.get_historical_pattern(event),
            return_exceptions=True,
        )
        return EnrichedEvent(base=event, **self.merge_results(results))

    def merge_results(self, results: list) -> dict:
        """Merge sub-enricher dicts; an Exception result contributes nothing."""
        merged: dict = {}
        for res in results:
            if isinstance(res, Exception):
                log.warning("enrichment field failed: %s", res)
                continue
            if res:
                merged.update(res)
        return merged

    # ── Valkey live state (sync gets, wrapped per-field) ─────────────────────

    async def get_vix_and_spot(self, event: dict) -> dict:
        idx = event.get("underlying_index") or "NIFTY"
        return {
            "india_vix_at_signal": self._vget("live:vix"),
            "nifty_level_at_signal": self._vget("live:spot:NIFTY"),
            "pcr_at_signal": self._vget(f"live:pcr:{idx}"),
        }

    async def get_fii_net(self, event: dict) -> dict:
        return {"fii_net_today": self._vget("live:fii_net:today")}

    def _vget(self, key: str) -> float | None:
        """Best-effort float read from Valkey; None when absent/unparseable."""
        if self._valkey is None:
            return None
        try:
            raw = self._valkey.get(key)  # type: ignore[union-attr]
            return float(raw) if raw is not None else None
        except Exception as exc:
            log.warning("valkey get %s failed: %s", key, exc)
            return None

    # ── ClickHouse history reads ─────────────────────────────────────────────

    async def get_max_pain(self, event: dict) -> dict:
        if not event.get("expiry_date"):
            return {"max_pain_at_signal": None}
        idx = event.get("underlying_index") or event.get("symbol", "")
        val = self._ch_scalar(
            """
            SELECT max_pain_strike FROM flow.max_pain_history
            WHERE symbol = %(s)s AND expiry_date = %(e)s
            ORDER BY snapshot_time DESC LIMIT 1
            """,
            {"s": idx, "e": event["expiry_date"]},
        )
        return {"max_pain_at_signal": val}

    async def get_iv_rank(self, event: dict) -> dict:
        if not event.get("option_type"):
            return {"iv_rank_at_signal": None}
        idx = event.get("underlying_index") or event.get("symbol", "")
        current_iv = self._ch_scalar(
            """
            SELECT iv FROM flow.oi_snapshots
            WHERE symbol = %(s)s AND iv IS NOT NULL
            ORDER BY snapshot_time DESC LIMIT 1
            """,
            {"s": idx},
        )
        rng = self._ch_row(
            """
            SELECT min(iv), max(iv) FROM flow.oi_snapshots
            WHERE symbol = %(s)s AND iv IS NOT NULL
              AND snapshot_time >= now() - INTERVAL 365 DAY
            """,
            {"s": idx},
        )
        if current_iv is None or not rng or rng[0] is None or rng[1] is None:
            return {"iv_rank_at_signal": None}
        lo, hi = float(rng[0]), float(rng[1])
        if hi <= lo:
            return {"iv_rank_at_signal": None}
        rank = (float(current_iv) - lo) / (hi - lo) * 100.0
        return {"iv_rank_at_signal": max(0.0, min(100.0, rank))}

    async def get_earnings_proximity(self, event: dict) -> dict:
        if event.get("is_index"):
            return {"earnings_proximity_days": None}
        days = self._ch_scalar(
            """
            SELECT dateDiff('day', today(), min(date)) FROM flow.alternative_data
            WHERE source = 'EARNINGS_CALENDAR' AND metric_name = %(sym)s
              AND date >= today()
            """,
            {"sym": event.get("symbol", "")},
        )
        return {"earnings_proximity_days": int(days) if days is not None else None}

    async def get_insider_activity(self, event: dict) -> dict:
        if event.get("is_index"):
            return {"insider_activity_30d": "[]"}
        rows = self._ch_rows(
            """
            SELECT date, metric_name, metric_value, metadata
            FROM flow.alternative_data
            WHERE source = 'BSE_INSIDER' AND metric_name = %(sym)s
              AND date >= today() - 30
            ORDER BY date DESC
            """,
            {"sym": event.get("symbol", "")},
        )
        items = [
            {"date": str(r[0]), "type": r[1], "value": r[2], "meta": r[3]}
            for r in rows
        ]
        return {"insider_activity_30d": json.dumps(items)}

    async def get_sector_fii_net(self, event: dict) -> dict:
        sector = SECTOR_MAP.get(str(event.get("symbol", "")).upper())
        if sector is None:
            return {"sector_fii_net_today": None}
        val = self._ch_scalar(
            """
            SELECT sum(fii_net_value) FROM flow.fii_dii_daily
            WHERE date = today() AND symbol IN %(syms)s
            """,
            {"syms": [s for s, sec in SECTOR_MAP.items() if sec == sector]},
        )
        return {"sector_fii_net_today": float(val) if val is not None else 0.0}

    async def get_delivery_avg(self, event: dict) -> dict:
        if event.get("is_index"):
            return {"delivery_pct_30d_avg": None}
        val = self._ch_scalar(
            """
            SELECT delivery_30d_avg FROM flow.bhavcopy_daily
            WHERE symbol = %(sym)s AND instrument_type = 'EQ'
            ORDER BY date DESC LIMIT 1
            """,
            {"sym": event.get("symbol", "")},
        )
        return {"delivery_pct_30d_avg": float(val) if val is not None else None}

    async def get_youtube_mentions(self, event: dict) -> dict:
        cnt = self._ch_scalar(
            """
            SELECT count() FROM flow.youtube_mentions
            WHERE ticker = %(sym)s AND ts >= now() - INTERVAL 7 DAY
            """,
            {"sym": event.get("symbol", "")},
        )
        return {"youtube_mentions_7d": int(cnt) if cnt is not None else 0}

    async def get_bulk_block_7d(self, event: dict) -> dict:
        rows = self._ch_rows(
            """
            SELECT date, source, metric_value FROM flow.alternative_data
            WHERE source IN ('NSE_BLOCK', 'BSE_BULK') AND metric_name = %(sym)s
              AND date >= today() - 7
            ORDER BY date DESC
            """,
            {"sym": event.get("symbol", "")},
        )
        items = [
            {"date": str(r[0]), "type": r[1], "notional_inr": r[2]} for r in rows
        ]
        return {"bulk_block_7d": json.dumps(items)}

    async def get_historical_pattern(self, event: dict) -> dict:
        if not event.get("strike") or not event.get("expiry_date"):
            return {"historical_pattern": "[]"}
        rows = self._ch_rows(
            """
            SELECT expiry_date, max(open_interest) FROM flow.bhavcopy_daily
            WHERE symbol = %(sym)s AND strike = %(k)s AND option_type = %(ot)s
            GROUP BY expiry_date ORDER BY expiry_date DESC LIMIT 6
            """,
            {
                "sym": event.get("symbol", ""),
                "k": event.get("strike"),
                "ot": event.get("option_type", ""),
            },
        )
        items = [{"expiry": str(r[0]), "peak_oi": r[1]} for r in rows]
        return {"historical_pattern": json.dumps(items)}

    # ── ClickHouse helpers (all best-effort, neutral on failure) ─────────────

    def _ch_row(self, sql: str, params: dict) -> tuple | None:
        if self._ch is None:
            return None
        try:
            res = self._ch.query(sql, parameters=params)  # type: ignore[union-attr]
            rows = res.result_rows
            return tuple(rows[0]) if rows else None
        except Exception as exc:
            log.warning("clickhouse query failed: %s", exc)
            return None

    def _ch_rows(self, sql: str, params: dict) -> list:
        if self._ch is None:
            return []
        try:
            res = self._ch.query(sql, parameters=params)  # type: ignore[union-attr]
            return list(res.result_rows)
        except Exception as exc:
            log.warning("clickhouse query failed: %s", exc)
            return []

    def _ch_scalar(self, sql: str, params: dict):
        row = self._ch_row(sql, params)
        return row[0] if row else None
