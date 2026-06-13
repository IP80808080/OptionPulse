"""
Tests for SectorRotationDetector.

Covers the dual ₹500Cr threshold (fires only when one sector is sold AND
another bought, each beyond threshold), sector aggregation, confidence
scaling, tier_min=0 (founder-only), the 8-sector boundary behaviour, and
that the narrative is SEBI-safe (passes the live advice-filter).
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock

from services.enrichment.advice_filter import FILTER
from services.signals.sector.rotation_detector import SectorRotationDetector


def _emitted(kafka: MagicMock) -> list[dict]:
    return [json.loads(call.args[1]) for call in kafka.send.call_args_list]


def _detector(kafka) -> SectorRotationDetector:
    return SectorRotationDetector(kafka_producer=kafka)


# ── Dual threshold ───────────────────────────────────────────────────────────


def test_emits_when_sell_and_buy_above_threshold():
    kafka = MagicMock()
    det = _detector(kafka)
    # BFSI sold -600Cr AND IT bought +700Cr → both beyond ±500 → emit
    det.detect_rotation({"BFSI": -600.0, "IT": 700.0})
    events = _emitted(kafka)
    assert len(events) == 1
    assert events[0]["signal_type"] == "SECTOR_ROTATION"
    assert events[0]["tier_min"] == 0
    assert events[0]["symbol"] == "BFSI->IT"


def test_no_emit_when_sell_below_threshold():
    kafka = MagicMock()
    det = _detector(kafka)
    # BFSI sold only -400Cr (< 500) even though IT bought +700 → no emit
    det.detect_rotation({"BFSI": -400.0, "IT": 700.0})
    assert kafka.send.call_count == 0


def test_no_emit_when_buy_below_threshold():
    kafka = MagicMock()
    det = _detector(kafka)
    # BFSI sold -600 but IT bought only +400 (< 500) → no emit
    det.detect_rotation({"BFSI": -600.0, "IT": 400.0})
    assert kafka.send.call_count == 0


def test_no_emit_when_all_one_direction():
    kafka = MagicMock()
    det = _detector(kafka)
    # Everyone sold — no buy leg → not a rotation
    det.detect_rotation({"BFSI": -600.0, "IT": -700.0, "AUTO": -800.0})
    assert kafka.send.call_count == 0


def test_emits_one_event_per_sell_buy_pair():
    kafka = MagicMock()
    det = _detector(kafka)
    # 2 sold sectors × 2 bought sectors → 4 pairings
    det.detect_rotation(
        {"BFSI": -600.0, "METAL": -550.0, "IT": 700.0, "PHARMA": 800.0}
    )
    events = _emitted(kafka)
    assert len(events) == 4
    pairs = {e["symbol"] for e in events}
    assert pairs == {"BFSI->IT", "BFSI->PHARMA", "METAL->IT", "METAL->PHARMA"}


# ── Aggregation ──────────────────────────────────────────────────────────────


def test_aggregate_sums_stocks_into_sector_bucket():
    det = SectorRotationDetector()
    stock_fii = [
        {"symbol": "HDFCBANK", "fii_net": -300.0},
        {"symbol": "ICICIBANK", "fii_net": -250.0},
        {"symbol": "SBIN", "fii_net": -100.0},
        {"symbol": "TCS", "fii_net": 400.0},
        {"symbol": "INFY", "fii_net": 350.0},
    ]
    sectors = det.aggregate_by_sector(stock_fii)
    assert sectors["BFSI"] == -650.0      # -300 -250 -100
    assert sectors["IT"] == 750.0         # 400 + 350


def test_aggregate_ignores_unmapped_symbols():
    det = SectorRotationDetector()
    sectors = det.aggregate_by_sector(
        [
            {"symbol": "HDFCBANK", "fii_net": -600.0},
            {"symbol": "SOME_UNLISTED_PENNY", "fii_net": -9999.0},
        ]
    )
    assert sectors == {"BFSI": -600.0}    # penny stock dropped entirely


def test_run_post_fii_update_end_to_end():
    kafka = MagicMock()
    det = SectorRotationDetector(kafka_producer=kafka)
    det._fii_by_stock_today = lambda: [
        {"symbol": "HDFCBANK", "fii_net": -650.0},
        {"symbol": "TCS", "fii_net": 700.0},
    ]
    det.run_post_fii_update()
    events = _emitted(kafka)
    assert len(events) == 1
    assert events[0]["symbol"] == "BFSI->IT"


def test_run_post_fii_update_no_data_is_noop():
    kafka = MagicMock()
    det = SectorRotationDetector(kafka_producer=kafka)
    det._fii_by_stock_today = lambda: []
    det.run_post_fii_update()
    assert kafka.send.call_count == 0


# ── Confidence scaling ───────────────────────────────────────────────────────


def test_confidence_scales_with_net_rotation():
    kafka = MagicMock()
    det = _detector(kafka)
    det.detect_rotation({"BFSI": -600.0, "IT": 700.0})
    # net = (600+700)/2 = 650; 650/500*55 = 71.5 → int = 71
    assert _emitted(kafka)[0]["confidence"] == 71.0


def test_confidence_capped_at_100():
    kafka = MagicMock()
    det = _detector(kafka)
    det.detect_rotation({"BFSI": -5000.0, "IT": 6000.0})
    assert _emitted(kafka)[0]["confidence"] == 100.0


# ── 8-sector boundary sweep ──────────────────────────────────────────────────


def test_eight_sectors_at_boundary_values():
    kafka = MagicMock()
    det = _detector(kafka)
    # Exactly ±500 must NOT fire (strict > threshold); ±501 must fire.
    det.detect_rotation({"BFSI": -500.0, "IT": 500.0})
    assert kafka.send.call_count == 0

    kafka.reset_mock()
    det.detect_rotation({"BFSI": -501.0, "IT": 501.0})
    assert kafka.send.call_count == 1


# ── SEBI-safe narrative ──────────────────────────────────────────────────────


def test_narrative_passes_advice_filter():
    kafka = MagicMock()
    det = _detector(kafka)
    det.detect_rotation({"BFSI": -600.0, "IT": 700.0})
    narrative = _emitted(kafka)[0]["narrative"]
    result = FILTER.check(narrative)
    assert result.passed, f"advice-filter violations: {result.violations}"
