"""
OptionChainSignalEmitter — emits OI_VELOCITY, PCR_EXTREME, MAX_PAIN_DIVERGENCE
FlowEvents to Redpanda topic flow.events.

Signal tier assignments:
  OI_VELOCITY      → tier_min=0 (FOUNDER only — raw velocity is information advantage)
  PCR_EXTREME      → tier_min=0 (extreme) / tier_min=1 (high, paid)
  MAX_PAIN_DIVERGENCE → tier_min=1 (paid tier minimum)
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime

try:
    from zoneinfo import ZoneInfo  # type: ignore[import]
except ImportError:
    try:
        from backports.zoneinfo import ZoneInfo  # type: ignore[import,no-redef]
    except ImportError:
        ZoneInfo = None  # type: ignore[assignment]

log = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata") if ZoneInfo else None


class OptionChainSignalEmitter:
    """
    Builds FlowEvent dicts from option chain metrics and publishes to Redpanda.
    kafka_producer is optional — if None, events are logged (useful in tests / dry-run).
    """

    def __init__(self, kafka_producer: object = None) -> None:
        self._kafka = kafka_producer

    # ── Public emitters ──────────────────────────────────────────────────────

    def emit_oi_velocity(
        self,
        symbol: str,
        strike: float,
        option_type: str,
        velocity: float,
        elapsed_min: float,
        snapshot: dict,
    ) -> dict:
        """
        OI_VELOCITY: OI growing at > threshold lots/min for a single strike.
        Founder-only (tier_min=0) — raw velocity data is competitive advantage.
        Confidence scales with magnitude relative to threshold.
        """
        from services.ingestion.option_chain.scraper import (
            _INDEX_VELOCITY_THRESHOLD,
            _STOCK_VELOCITY_THRESHOLD,
            INDEX_SYMBOLS,
        )

        threshold = (
            _INDEX_VELOCITY_THRESHOLD
            if symbol in INDEX_SYMBOLS
            else _STOCK_VELOCITY_THRESHOLD
        )
        confidence = min(100.0, (velocity / threshold) * 60.0)
        oi_delta = int(velocity * elapsed_min)

        event = self._build_event(
            signal_type="OI_VELOCITY",
            symbol=f"{symbol}{int(strike)}{option_type}",
            underlying_index=symbol,
            strike=strike,
            option_type=option_type,
            confidence=confidence,
            tier_min=0,
            oi_change=oi_delta,
            pcr=snapshot.get("pcr", 0.0),
            india_vix=snapshot.get("india_vix", 0.0),
            max_pain=snapshot.get("max_pain", 0.0),
            gex_total=snapshot.get("gex_total", 0.0),
        )
        self._publish(event)
        return event

    def emit_pcr_extreme(self, symbol: str, pcr: float, snapshot: dict) -> dict:
        """
        PCR_EXTREME: put/call ratio outside 0.5–1.5 band.
        Extreme (<0.4 or >1.6) → confidence=80, tier_min=0.
        High (<0.5 or >1.5)    → confidence=60, tier_min=1.
        """
        if pcr < 0.4 or pcr > 1.6:
            confidence = 80.0
            tier_min = 0
        elif pcr < 0.5 or pcr > 1.5:
            confidence = 60.0
            tier_min = 1
        else:
            return {}

        event = self._build_event(
            signal_type="PCR_EXTREME",
            symbol=symbol,
            underlying_index=symbol,
            strike=0.0,
            option_type="",
            confidence=confidence,
            tier_min=tier_min,
            oi_change=0,
            pcr=pcr,
            india_vix=snapshot.get("india_vix", 0.0),
            max_pain=snapshot.get("max_pain", 0.0),
            gex_total=snapshot.get("gex_total", 0.0),
        )
        self._publish(event)
        return event

    def emit_max_pain_divergence(
        self, symbol: str, max_pain: float, spot: float, snapshot: dict
    ) -> dict:
        """
        MAX_PAIN_DIVERGENCE: spot > 200 pts from max pain (NIFTY) or > 300 pts (others).
        Confidence scales with divergence magnitude.
        Paid tier minimum (tier_min=1) — gravitational pull is visible to paid subscribers.
        """
        divergence = abs(spot - max_pain)
        threshold = 200.0 if symbol == "NIFTY" else 300.0
        confidence = min(100.0, (divergence / threshold) * 60.0)

        event = self._build_event(
            signal_type="MAX_PAIN_DIVERGENCE",
            symbol=symbol,
            underlying_index=symbol,
            strike=max_pain,
            option_type="",
            confidence=confidence,
            tier_min=1,
            oi_change=0,
            pcr=snapshot.get("pcr", 0.0),
            india_vix=snapshot.get("india_vix", 0.0),
            max_pain=max_pain,
            gex_total=snapshot.get("gex_total", 0.0),
        )
        self._publish(event)
        return event

    # ── Internals ────────────────────────────────────────────────────────────

    @staticmethod
    def _build_event(
        signal_type: str,
        symbol: str,
        underlying_index: str,
        strike: float,
        option_type: str,
        confidence: float,
        tier_min: int,
        oi_change: int,
        pcr: float,
        india_vix: float,
        max_pain: float,
        gex_total: float,
    ) -> dict:
        now = datetime.now(IST) if IST else datetime.utcnow()
        return {
            "event_id": str(uuid.uuid4()),
            "timestamp_ms": int(now.timestamp() * 1000),
            "symbol": symbol,
            "underlying_index": underlying_index,
            "lot_size": 0,
            "expiry_series": "",
            "expiry_date": "",
            "strike": strike,
            "option_type": option_type,
            "is_index": underlying_index in ("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"),
            "oi_change": oi_change,
            "oi_5d_avg": 0.0,
            "pcr": pcr,
            "iv_rank": 0.0,
            "signal_type": signal_type,
            "confidence": confidence,
            "india_vix": india_vix,
            "fii_net_today": 0.0,
            "max_pain": max_pain,
            "gex_total": gex_total,
            "days_to_expiry": 0,
            "notional_inr": 0.0,
            "narrative": "",
            "tier_min": tier_min,
            # B-DATA-1 / ADR-0023: every option-chain signal is derived from the
            # NSE-hidden option-chain API, so it is NOT paid-cleared — the paid
            # delivery allowlist blocks it regardless of tier_min (PRB-007).
            "source": "nse_hidden",
        }

    def _publish(self, event: dict) -> None:
        if not event:
            return
        if not self._kafka:
            log.debug("SignalEmitter (no kafka): %s %s conf=%.0f",
                      event["signal_type"], event["symbol"], event["confidence"])
            return
        try:
            payload = json.dumps(event).encode()
            key = event["symbol"].encode()
            self._kafka.send("flow.events", payload, key=key)  # type: ignore[union-attr]
        except Exception as exc:
            log.error("Kafka send flow.events failed: %s", exc)
