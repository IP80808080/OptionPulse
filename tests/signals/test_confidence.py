"""Tests for the P2.6 ConfidenceEngine — multiplier math + tier-floor assignment.

Pure stdlib (dataclasses + random); no async, no third-party deps — safe to
collect in the minimal-dependency `-k` CI jobs. No test name contains a CI
keyword (delivery/billing/auth/advice).
"""

from __future__ import annotations

import random

import pytest

from services.signals.confidence import ConfidenceContext, ConfidenceEngine

ENGINE = ConfidenceEngine()


def _ctx(
    *,
    vix: float = 16.0,
    fii_net: float = 0.0,
    pcr: float = 1.0,
    dte: int = 5,
    direction: str = "neutral",
    fii_aligned: bool = False,
    pcr_extreme: bool = False,
) -> ConfidenceContext:
    return ConfidenceContext(
        india_vix=vix,
        fii_net_today=fii_net,
        pcr=pcr,
        days_to_expiry=dte,
        signal_direction=direction,
        fii_signal_alignment=fii_aligned,
        pcr_extreme=pcr_extreme,
    )


# ── compute(): multiplier math ────────────────────────────────────────────────


def test_all_multipliers_compound_and_cap_at_100():
    """VIX>20 ×1.2, aligned ×1.15, PCR extreme ×1.2, 1 DTE ×1.3 → capped at 100."""
    ctx = _ctx(vix=22.0, fii_aligned=True, pcr_extreme=True, dte=1)
    # 50 * 1.2 * 1.15 * 1.2 * 1.3 = 107.64 → capped
    assert ENGINE.compute(50.0, ctx) == 100.0


def test_low_vix_and_misaligned_dampen_score():
    """VIX<13 ×0.8, misaligned ×0.85, no PCR/expiry boost → 50 → 34.0."""
    ctx = _ctx(vix=11.0, fii_aligned=False, pcr_extreme=False, dte=5)
    assert ENGINE.compute(50.0, ctx) == pytest.approx(34.0)


def test_neutral_vix_band_applies_no_vix_multiplier():
    # VIX exactly in [13, 20] → no VIX adjustment; only the misalignment ×0.85.
    for vix in (13.0, 16.0, 20.0):
        ctx = _ctx(vix=vix, fii_aligned=True)  # aligned ×1.15 only
        assert ENGINE.compute(40.0, ctx) == pytest.approx(40.0 * 1.15)


def test_expiry_multiplier_boundary():
    # DTE <= 2 gets the ×1.3 urgency boost; DTE 3 does not.
    near = _ctx(dte=2, fii_aligned=True)
    far = _ctx(dte=3, fii_aligned=True)
    assert ENGINE.compute(40.0, near) == pytest.approx(40.0 * 1.15 * 1.3)
    assert ENGINE.compute(40.0, far) == pytest.approx(40.0 * 1.15)


def test_pcr_extreme_multiplier_only_when_flagged():
    base = _ctx(fii_aligned=True, pcr_extreme=False)
    extreme = _ctx(fii_aligned=True, pcr_extreme=True)
    assert ENGINE.compute(40.0, base) == pytest.approx(40.0 * 1.15)
    assert ENGINE.compute(40.0, extreme) == pytest.approx(40.0 * 1.15 * 1.2)


def test_score_never_exceeds_100_over_random_inputs():
    """Property: no multiplier combination can push confidence above 100."""
    rng = random.Random(2026)
    for _ in range(1000):
        ctx = _ctx(
            vix=rng.uniform(5.0, 60.0),
            fii_net=rng.uniform(-5000.0, 5000.0),
            pcr=rng.uniform(0.1, 3.0),
            dte=rng.randint(0, 30),
            fii_aligned=rng.random() > 0.5,
            pcr_extreme=rng.random() > 0.5,
        )
        base = rng.uniform(0.0, 100.0)
        score = ENGINE.compute(base, ctx)
        assert 0.0 <= score <= 100.0


def test_zero_base_score_stays_zero():
    ctx = _ctx(vix=22.0, fii_aligned=True, pcr_extreme=True, dte=1)
    assert ENGINE.compute(0.0, ctx) == 0.0


# ── tier_min_from_confidence(): tier-floor assignment ─────────────────────────


def test_founder_only_signal_ignores_confidence():
    assert ENGINE.tier_min_from_confidence("OI_VELOCITY", 30) == 0
    assert ENGINE.tier_min_from_confidence("OI_VELOCITY", 99) == 0
    assert ENGINE.tier_min_from_confidence("YOUTUBE_SENTIMENT", 100) == 0


def test_paid_signal_threshold_at_60():
    assert ENGINE.tier_min_from_confidence("OI_SPIKE", 55) == 0  # below 60 → founder
    assert ENGINE.tier_min_from_confidence("OI_SPIKE", 60) == 1  # >= 60 → paid
    assert ENGINE.tier_min_from_confidence("OI_SPIKE", 90) == 1


def test_trial_signal_threshold_at_80():
    assert ENGINE.tier_min_from_confidence("BULK_DEAL", 85) == 2  # >= 80 → trial
    assert ENGINE.tier_min_from_confidence("BULK_DEAL", 80) == 2
    assert ENGINE.tier_min_from_confidence("BULK_DEAL", 79) == 1  # below 80 → paid


def test_unknown_signal_defaults_to_founder_only():
    assert ENGINE.tier_min_from_confidence("SOME_NEW_SIGNAL", 95) == 0


@pytest.mark.parametrize(
    "signal_type,conf,expected",
    [
        ("GEX_FLIP", 10, 0),
        ("SECTOR_ROTATION", 100, 0),
        ("PCR_EXTREME", 60, 1),
        ("PCR_EXTREME", 59, 0),
        ("FII_ACCUMULATION", 80, 2),
        ("FII_ACCUMULATION", 70, 1),
        ("PCR_TREND", 81, 2),
    ],
)
def test_tier_min_parametrized(signal_type: str, conf: float, expected: int):
    assert ENGINE.tier_min_from_confidence(signal_type, conf) == expected
