"""
Tests for DeliverySpikeDetector.

Covers the dual delivery+volume threshold (fires only when BOTH ratios ≥ 2×),
the MIN_DELIVERY_PCT floor, confidence scaling, tier_min=1, the TOP_200_LIQUID
gate, and that the narrative is SEBI-safe (passes the live advice-filter).
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock

from services.enrichment.advice_filter import FILTER
from services.signals.delivery.spike_detector import (
    TOP_200_LIQUID,
    DeliverySpikeDetector,
)


def _emitted(kafka: MagicMock) -> list[dict]:
    return [json.loads(call.args[1]) for call in kafka.send.call_args_list]


def _detector(kafka, volume_avg):
    """Detector whose 30-day volume average is stubbed to ``volume_avg``."""
    det = DeliverySpikeDetector(kafka_producer=kafka)
    det._volume_avg_30d = lambda symbol: volume_avg
    return det


# ── Dual threshold ───────────────────────────────────────────────────────────


def test_emits_when_both_ratios_above_threshold():
    kafka = MagicMock()
    det = _detector(kafka, volume_avg=1_000_000.0)
    # delivery 42/20 = 2.1×; volume 2.1M/1M = 2.1× → both ≥ 2 → emit
    det.check_delivery_spike(
        "RELIANCE",
        {"delivery_pct": 42.0, "delivery_30d_avg": 20.0, "volume": 2_100_000.0},
    )
    events = _emitted(kafka)
    assert len(events) == 1
    assert events[0]["signal_type"] == "DELIVERY_SPIKE"
    assert events[0]["tier_min"] == 1


def test_no_emit_when_volume_ratio_below_threshold():
    kafka = MagicMock()
    det = _detector(kafka, volume_avg=1_000_000.0)
    # delivery 2.1× but volume 1.8M/1M = 1.8× < 2 → no emit
    det.check_delivery_spike(
        "TCS",
        {"delivery_pct": 42.0, "delivery_30d_avg": 20.0, "volume": 1_800_000.0},
    )
    assert kafka.send.call_count == 0


def test_no_emit_when_delivery_ratio_below_threshold():
    kafka = MagicMock()
    det = _detector(kafka, volume_avg=1_000_000.0)
    # delivery 38/20 = 1.9× < 2 (volume fine) → no emit
    det.check_delivery_spike(
        "INFY",
        {"delivery_pct": 38.0, "delivery_30d_avg": 20.0, "volume": 3_000_000.0},
    )
    assert kafka.send.call_count == 0


def test_no_emit_below_min_delivery_pct():
    kafka = MagicMock()
    det = _detector(kafka, volume_avg=1_000_000.0)
    # delivery 15% < MIN_DELIVERY_PCT (20%) even though ratio 15/5 = 3× → no emit
    det.check_delivery_spike(
        "SBIN",
        {"delivery_pct": 15.0, "delivery_30d_avg": 5.0, "volume": 5_000_000.0},
    )
    assert kafka.send.call_count == 0


def test_no_emit_without_history():
    kafka = MagicMock()
    det = _detector(kafka, volume_avg=1_000_000.0)
    # delivery_30d_avg = 0 → not enough history → no emit (no div-by-zero)
    det.check_delivery_spike(
        "ITC",
        {"delivery_pct": 42.0, "delivery_30d_avg": 0.0, "volume": 5_000_000.0},
    )
    assert kafka.send.call_count == 0


# ── Confidence scaling ───────────────────────────────────────────────────────


def test_confidence_scales_with_ratios():
    kafka = MagicMock()
    det = _detector(kafka, volume_avg=1_000_000.0)
    det.check_delivery_spike(
        "AXISBANK",
        {"delivery_pct": 42.0, "delivery_30d_avg": 20.0, "volume": 2_100_000.0},
    )
    # (2.1/2*55) + (2.1/2*10) = 57.75 + 10.5 = 68 → int(68)
    assert _emitted(kafka)[0]["confidence"] == 68.0


def test_confidence_capped_at_100():
    kafka = MagicMock()
    det = _detector(kafka, volume_avg=1_000_000.0)
    # huge ratios → confidence clamps at 100
    det.check_delivery_spike(
        "LT",
        {"delivery_pct": 90.0, "delivery_30d_avg": 10.0, "volume": 50_000_000.0},
    )
    assert _emitted(kafka)[0]["confidence"] == 100.0


# ── TOP_200_LIQUID gate ──────────────────────────────────────────────────────


def test_run_post_bhavcopy_only_queries_listed_symbols():
    queried: list[str] = []

    det = DeliverySpikeDetector()
    det._latest_bhavcopy = lambda symbol: queried.append(symbol) or None

    det.run_post_bhavcopy()
    assert queried == TOP_200_LIQUID            # exactly the curated list, in order
    assert "SOME_UNLISTED_PENNY" not in queried


# ── SEBI-safe narrative ──────────────────────────────────────────────────────


def test_narrative_passes_advice_filter():
    kafka = MagicMock()
    det = _detector(kafka, volume_avg=1_000_000.0)
    det.check_delivery_spike(
        "RELIANCE",
        {"delivery_pct": 42.0, "delivery_30d_avg": 20.0, "volume": 2_100_000.0},
    )
    narrative = _emitted(kafka)[0]["narrative"]
    result = FILTER.check(narrative)
    assert result.passed, f"advice-filter violations: {result.violations}"
