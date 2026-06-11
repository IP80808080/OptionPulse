"""GEX signal emitter — GEX_FLIP and GEX_EXTREME FlowEvents to Redpanda."""
from __future__ import annotations

import json
import logging
from datetime import datetime

from .calculator import GEXCalculator, GEXProfile

logger = logging.getLogger(__name__)


class GEXSignalEmitter:
    def __init__(self, kafka_producer, gex_calculator: GEXCalculator, ch_client=None):
        self._producer = kafka_producer
        self._calc = gex_calculator
        self._ch = ch_client

    def process_snapshot(
        self,
        symbol: str,
        strikes: list[dict],
        spot: float,
        snapshot_time: datetime,
    ) -> None:
        profile = self._calc.compute_gex_profile(strikes, spot, symbol)
        self._store_gex_snapshot(symbol, profile, snapshot_time)

        is_flip = self._calc.detect_gex_flip(symbol, profile.total_gex)
        percentile = self._calc.compute_gex_percentile(symbol, profile.total_gex)
        is_extreme = self._calc.is_gex_extreme(percentile)

        if is_flip:
            self._emit_gex_flip(symbol, profile)
        if is_extreme:
            self._emit_gex_extreme(symbol, profile, percentile)

    def _emit_gex_flip(self, symbol: str, profile: GEXProfile) -> None:
        flip_strike = profile.gamma_flip_strike
        narrative = (
            f"GEX crossed zero: {profile.total_gex:+.0f}. "
            f"Gamma flip strike: {flip_strike}."
        )
        event = {
            "signal_type": "GEX_FLIP",
            "symbol": symbol,
            "underlying_index": symbol,
            "gex_total": profile.total_gex,
            "confidence": 90,
            "tier_min": 0,
            "narrative": narrative,
        }
        self._publish(symbol, event)
        logger.info("GEX_FLIP emitted for %s: total_gex=%+.0f", symbol, profile.total_gex)

    def _emit_gex_extreme(
        self, symbol: str, profile: GEXProfile, percentile: float
    ) -> None:
        confidence = int(abs(percentile - 50) * 2)
        narrative = (
            f"GEX at {percentile:.0f}th percentile (52-week). "
            f"Total: {profile.total_gex:+.0f}."
        )
        event = {
            "signal_type": "GEX_EXTREME",
            "symbol": symbol,
            "underlying_index": symbol,
            "gex_total": profile.total_gex,
            "confidence": confidence,
            "tier_min": 0,
            "narrative": narrative,
        }
        self._publish(symbol, event)
        logger.info(
            "GEX_EXTREME emitted for %s: total_gex=%+.0f pct=%.1f",
            symbol, profile.total_gex, percentile,
        )

    def _store_gex_snapshot(
        self, symbol: str, profile: GEXProfile, snapshot_time: datetime
    ) -> None:
        if self._ch is None:
            return
        rows = [
            (
                snapshot_time,
                symbol,
                None,  # expiry_date — populated by caller if available
                s.strike,
                "CE",
                0.0,  # gamma — CE side placeholder
                0,    # oi
                0,    # lot_size
                profile.spot,
                s.ce_gex,
                0.0,  # gex_cumulative — computed separately if needed
            )
            for s in profile.per_strike
        ]
        try:
            self._ch.insert(
                "flow.gex_snapshots",
                rows,
                column_names=[
                    "snapshot_time", "symbol", "expiry_date", "strike",
                    "option_type", "gamma", "oi", "lot_size", "spot_price",
                    "gex_contribution", "gex_cumulative",
                ],
            )
        except Exception as exc:
            logger.warning("gex_snapshots insert failed: %s", exc)

    def _publish(self, symbol: str, event: dict) -> None:
        try:
            self._producer.send(
                "flow.events",
                json.dumps(event).encode(),
                key=symbol.encode(),
            )
        except Exception as exc:
            logger.warning("Kafka publish failed: %s", exc)
