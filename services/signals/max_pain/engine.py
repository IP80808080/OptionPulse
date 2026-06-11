"""Max Pain Engine — compute max pain strike and emit MAX_PAIN_DIVERGENCE signals."""
from __future__ import annotations

import json
import logging
from datetime import datetime

from services.signals.gex.calculator import _FALLBACK_LOT_SIZE, LOT_SIZES

logger = logging.getLogger(__name__)

_DIVERGENCE_THRESHOLDS = {
    "NIFTY": 200,
    "BANKNIFTY": 300,
    "FINNIFTY": 150,
    "MIDCPNIFTY": 150,
}
_DEFAULT_THRESHOLD = 150


class MaxPainEngine:
    def __init__(self, ch_client=None, kafka_producer=None):
        self._ch = ch_client
        self._producer = kafka_producer

    def compute_and_store(
        self,
        symbol: str,
        strikes: list[dict],
        spot: float,
        snapshot_time: datetime,
        expiry_date=None,
    ) -> float:
        lot_size = LOT_SIZES.get(symbol, _FALLBACK_LOT_SIZE)
        pain_map: dict[float, float] = {}

        candidate_strikes = [float(s["strike"]) for s in strikes]
        for candidate in candidate_strikes:
            seller_loss = 0.0
            for s in strikes:
                k = float(s["strike"])
                ce_oi = s.get("ce_oi", 0) or 0
                pe_oi = s.get("pe_oi", 0) or 0
                ce_loss = max(0.0, k - candidate) * ce_oi * lot_size
                pe_loss = max(0.0, candidate - k) * pe_oi * lot_size
                seller_loss += ce_loss + pe_loss
            pain_map[candidate] = seller_loss

        max_pain_strike = min(pain_map, key=pain_map.get)  # type: ignore[arg-type]

        total_ce_oi = sum(s.get("ce_oi", 0) or 0 for s in strikes)
        total_pe_oi = sum(s.get("pe_oi", 0) or 0 for s in strikes)
        pcr = total_pe_oi / total_ce_oi if total_ce_oi > 0 else 0.0

        self._store(
            symbol, expiry_date, snapshot_time, max_pain_strike,
            spot, abs(spot - max_pain_strike), total_ce_oi, total_pe_oi, pcr,
        )
        self.check_max_pain_divergence(symbol, max_pain_strike, spot)
        return max_pain_strike

    def check_max_pain_divergence(
        self, symbol: str, max_pain: float, spot: float
    ) -> None:
        threshold = _DIVERGENCE_THRESHOLDS.get(symbol, _DEFAULT_THRESHOLD)
        divergence = abs(spot - max_pain)
        if divergence > threshold:
            confidence = min(100, int(divergence / threshold * 55))
            event = {
                "signal_type": "MAX_PAIN_DIVERGENCE",
                "symbol": symbol,
                "underlying_index": symbol,
                "max_pain": max_pain,
                "confidence": confidence,
                "tier_min": 1,
                "narrative": (
                    f"Spot {spot:.0f} is {divergence:.0f} pts from max pain "
                    f"{max_pain:.0f} (threshold {threshold})."
                ),
            }
            self._publish(symbol, event)
            logger.info(
                "MAX_PAIN_DIVERGENCE: %s spot=%.0f max_pain=%.0f div=%.0f",
                symbol, spot, max_pain, divergence,
            )

    def _store(
        self,
        symbol: str,
        expiry_date,
        snapshot_time: datetime,
        max_pain_strike: float,
        spot: float,
        divergence: float,
        total_ce_oi: int,
        total_pe_oi: int,
        pcr: float,
    ) -> None:
        if self._ch is None:
            return
        try:
            self._ch.insert(
                "flow.max_pain_history",
                [(
                    snapshot_time, symbol,
                    expiry_date or snapshot_time.date(),
                    max_pain_strike, spot, divergence,
                    total_ce_oi, total_pe_oi, pcr,
                )],
                column_names=[
                    "snapshot_time", "symbol", "expiry_date",
                    "max_pain_strike", "spot_price", "divergence_points",
                    "total_ce_oi", "total_pe_oi", "pcr",
                ],
            )
        except Exception as exc:
            logger.warning("max_pain_history insert failed: %s", exc)

    def _publish(self, symbol: str, event: dict) -> None:
        if self._producer is None:
            return
        try:
            self._producer.send(
                "flow.events",
                json.dumps(event).encode(),
                key=symbol.encode(),
            )
        except Exception as exc:
            logger.warning("Kafka publish failed: %s", exc)
