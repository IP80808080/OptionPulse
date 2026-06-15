"""
Tests for OptionChainSignalEmitter.

Covers: OI_VELOCITY event structure + tier_min, PCR_EXTREME confidence + tier_min,
MAX_PAIN_DIVERGENCE confidence scaling + tier_min.
"""

from __future__ import annotations

from datetime import datetime

import pytest


def _emitter(kafka=None):
    from services.ingestion.option_chain.signals import OptionChainSignalEmitter
    return OptionChainSignalEmitter(kafka_producer=kafka)


def _snapshot(symbol="NIFTY", pcr=0.82, max_pain=22400.0, gex=1e9):
    return {
        "symbol": symbol,
        "timestamp": datetime(2026, 6, 9, 10, 0, 0),
        "underlying_value": 22500.0,
        "pcr": pcr,
        "max_pain": max_pain,
        "gex_total": gex,
        "india_vix": 14.5,
        "strikes": [],
    }


# ── OI_VELOCITY ───────────────────────────────────────────────────────────────


def test_oi_velocity_event_has_all_required_flowEvent_fields():
    emitter = _emitter()
    snap = _snapshot()
    event = emitter.emit_oi_velocity(
        symbol="NIFTY",
        strike=22500.0,
        option_type="CE",
        velocity=150_000.0,
        elapsed_min=3.0,
        snapshot=snap,
    )

    required = [
        "event_id", "timestamp_ms", "symbol", "underlying_index",
        "lot_size", "expiry_series", "expiry_date", "strike", "option_type",
        "is_index", "oi_change", "oi_5d_avg", "pcr", "iv_rank",
        "signal_type", "confidence", "india_vix", "fii_net_today",
        "max_pain", "gex_total", "days_to_expiry", "notional_inr",
        "narrative", "tier_min",
    ]
    for field in required:
        assert field in event, f"Missing required FlowEvent field: {field}"


def test_oi_velocity_tier_min_is_0():
    emitter = _emitter()
    event = emitter.emit_oi_velocity("NIFTY", 22500.0, "CE", 150_000.0, 3.0, _snapshot())
    assert event["tier_min"] == 0, "OI_VELOCITY must be founder-only (tier_min=0)"


def test_oi_velocity_signal_type_correct():
    emitter = _emitter()
    event = emitter.emit_oi_velocity("NIFTY", 22500.0, "CE", 150_000.0, 3.0, _snapshot())
    assert event["signal_type"] == "OI_VELOCITY"


def test_oi_velocity_confidence_scales_with_magnitude():
    emitter = _emitter()
    # velocity = 2× threshold → confidence = 2/1 × 60 = 120, capped at 100
    event_high = emitter.emit_oi_velocity("NIFTY", 22500.0, "CE", 200_000.0, 3.0, _snapshot())
    # velocity = threshold → confidence = 60
    event_at = emitter.emit_oi_velocity("NIFTY", 22500.0, "CE", 100_000.0, 3.0, _snapshot())
    assert event_high["confidence"] == pytest.approx(100.0)
    assert event_at["confidence"] == pytest.approx(60.0)


def test_oi_velocity_oi_change_computed_correctly():
    emitter = _emitter()
    # velocity=150K lots/min for elapsed=3 min → oi_change = 450K
    event = emitter.emit_oi_velocity("NIFTY", 22500.0, "CE", 150_000.0, 3.0, _snapshot())
    assert event["oi_change"] == 450_000


def test_oi_velocity_is_index_true_for_nifty():
    emitter = _emitter()
    event = emitter.emit_oi_velocity("NIFTY", 22500.0, "CE", 150_000.0, 3.0, _snapshot())
    assert event["is_index"] is True


def test_oi_velocity_is_index_false_for_stock():
    emitter = _emitter()
    snap = _snapshot(symbol="RELIANCE")
    event = emitter.emit_oi_velocity("RELIANCE", 1500.0, "CE", 15_000.0, 3.0, snap)
    assert event["is_index"] is False


def test_oi_velocity_symbol_includes_strike_and_type():
    emitter = _emitter()
    event = emitter.emit_oi_velocity("NIFTY", 22500.0, "CE", 150_000.0, 3.0, _snapshot())
    assert "22500" in event["symbol"]
    assert "CE" in event["symbol"]


def test_oi_velocity_publishes_to_kafka():
    from unittest.mock import MagicMock
    kafka = MagicMock()
    emitter = _emitter(kafka=kafka)
    emitter.emit_oi_velocity("NIFTY", 22500.0, "CE", 150_000.0, 3.0, _snapshot())
    kafka.send.assert_called_once()
    call_args = kafka.send.call_args
    assert call_args.args[0] == "flow.events"


# ── PCR_EXTREME ───────────────────────────────────────────────────────────────


def test_pcr_extreme_confidence_80_at_extreme_level():
    emitter = _emitter()
    event = emitter.emit_pcr_extreme("NIFTY", 0.35, _snapshot())  # PCR < 0.4
    assert event["confidence"] == pytest.approx(80.0)


def test_pcr_extreme_tier_min_0_at_extreme():
    emitter = _emitter()
    event = emitter.emit_pcr_extreme("NIFTY", 0.35, _snapshot())
    assert event["tier_min"] == 0


def test_pcr_extreme_confidence_60_at_high_level():
    emitter = _emitter()
    event = emitter.emit_pcr_extreme("NIFTY", 0.45, _snapshot())  # 0.4 < PCR < 0.5
    assert event["confidence"] == pytest.approx(60.0)


def test_pcr_extreme_tier_min_1_at_high_level():
    emitter = _emitter()
    event = emitter.emit_pcr_extreme("NIFTY", 0.45, _snapshot())
    assert event["tier_min"] == 1


def test_option_chain_signals_tagged_nse_hidden_not_paid_cleared():
    """B-DATA-1 / PRB-007: option-chain signals are NSE-hidden-derived, so even a
    tier_min=1 PCR_EXTREME / MAX_PAIN_DIVERGENCE carries source='nse_hidden' and is
    blocked by the paid allowlist (the tier_min=1 intent predates ADR-0023)."""
    from services.delivery.email.paid_alert_emailer import PAID_CLEARED_SOURCES

    emitter = _emitter()
    pcr = emitter.emit_pcr_extreme("NIFTY", 0.45, _snapshot())  # tier_min=1
    mpd = emitter.emit_max_pain_divergence("NIFTY", 24000.0, 23700.0, _snapshot())
    assert pcr["source"] == "nse_hidden"
    assert mpd["source"] == "nse_hidden"
    assert "nse_hidden" not in PAID_CLEARED_SOURCES


def test_pcr_extreme_returns_empty_dict_when_pcr_normal():
    emitter = _emitter()
    result = emitter.emit_pcr_extreme("NIFTY", 0.82, _snapshot())
    assert result == {}


def test_pcr_extreme_high_put_side_extreme():
    emitter = _emitter()
    event = emitter.emit_pcr_extreme("NIFTY", 1.7, _snapshot())  # PCR > 1.6
    assert event["confidence"] == pytest.approx(80.0)
    assert event["tier_min"] == 0


def test_pcr_extreme_high_put_side_moderate():
    emitter = _emitter()
    event = emitter.emit_pcr_extreme("NIFTY", 1.55, _snapshot())  # 1.5 < PCR < 1.6
    assert event["confidence"] == pytest.approx(60.0)
    assert event["tier_min"] == 1


# ── MAX_PAIN_DIVERGENCE ───────────────────────────────────────────────────────


def test_max_pain_divergence_confidence_scales_with_magnitude():
    emitter = _emitter()
    # NIFTY threshold = 200 pts; divergence = 200 → confidence = 60
    snap = _snapshot(max_pain=22300.0)
    event = emitter.emit_max_pain_divergence("NIFTY", 22300.0, 22500.0, snap)
    assert event["confidence"] == pytest.approx(60.0)


def test_max_pain_divergence_confidence_capped_at_100():
    emitter = _emitter()
    # divergence = 1000 pts >> 200 threshold → confidence capped at 100
    snap = _snapshot(max_pain=21500.0)
    event = emitter.emit_max_pain_divergence("NIFTY", 21500.0, 22500.0, snap)
    assert event["confidence"] == pytest.approx(100.0)


def test_max_pain_divergence_tier_min_is_1():
    emitter = _emitter()
    snap = _snapshot(max_pain=22300.0)
    event = emitter.emit_max_pain_divergence("NIFTY", 22300.0, 22500.0, snap)
    assert event["tier_min"] == 1, "MAX_PAIN_DIVERGENCE must be paid tier (tier_min=1)"


def test_max_pain_divergence_signal_type_correct():
    emitter = _emitter()
    snap = _snapshot(max_pain=22200.0)
    event = emitter.emit_max_pain_divergence("NIFTY", 22200.0, 22500.0, snap)
    assert event["signal_type"] == "MAX_PAIN_DIVERGENCE"


def test_max_pain_divergence_banknifty_uses_300pt_threshold():
    emitter = _emitter()
    # BankNifty threshold = 300; divergence = 300 → confidence = 60
    snap = _snapshot(symbol="BANKNIFTY", max_pain=48000.0)
    event = emitter.emit_max_pain_divergence("BANKNIFTY", 48000.0, 48300.0, snap)
    assert event["confidence"] == pytest.approx(60.0)


def test_max_pain_divergence_no_kafka_does_not_raise():
    emitter = _emitter(kafka=None)
    snap = _snapshot(max_pain=22000.0)
    # Should not raise even without kafka wired
    event = emitter.emit_max_pain_divergence("NIFTY", 22000.0, 22500.0, snap)
    assert event["signal_type"] == "MAX_PAIN_DIVERGENCE"
