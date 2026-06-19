"""P5.H2 — confidence multipliers load from the shared thresholds.toml, and the
BUG-24 FII-alignment primitive computes alignment from real flow.

Pure stdlib; no async, no third-party deps. No test name contains a CI keyword
(delivery/billing/auth/advice).
"""

from __future__ import annotations

import textwrap

import pytest

from services.signals.calibration import config as cfg
from services.signals.confidence import (
    ConfidenceContext,
    ConfidenceEngine,
    fii_aligned,
    signal_direction_for,
)

# ── config loader: single source of truth ─────────────────────────────────────


def test_multipliers_load_from_shipped_toml_not_constants():
    """The committed thresholds.toml carries the [confidence] section and the
    engine sources its values from it (G5/P5.H2 acceptance)."""
    section = cfg.load_confidence_multipliers()
    assert section, "shipped thresholds.toml must carry a [confidence] section"
    assert section["fii_aligned_mult"] == pytest.approx(1.15)
    assert section["vix_high"] == pytest.approx(20.0)
    assert cfg.config_version() == 1


def test_engine_reads_overridden_toml(tmp_path, monkeypatch):
    """Overriding the toml changes the loaded multipliers — proving they are NOT
    hardcoded Python constants."""
    toml = tmp_path / "thresholds.toml"
    toml.write_text(
        textwrap.dedent(
            """
            version = 9
            [confidence]
            fii_aligned_mult = 1.40
            paid_confidence_min = 70.0
            """
        ).strip()
    )
    monkeypatch.setenv("THRESHOLDS_PATH", str(toml))
    engine = ConfidenceEngine()
    assert engine.fii_aligned_mult == pytest.approx(1.40)
    assert engine.paid_confidence_min == pytest.approx(70.0)
    # An unspecified key falls back to the default.
    assert engine.fii_opposed_mult == pytest.approx(ConfidenceEngine.FII_OPPOSED_MULT)
    assert cfg.config_version() == 9


def test_missing_toml_falls_back_to_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("THRESHOLDS_PATH", str(tmp_path / "does_not_exist.toml"))
    assert cfg.load_confidence_multipliers() == {}
    engine = ConfidenceEngine()
    assert engine.fii_aligned_mult == pytest.approx(ConfidenceEngine.FII_ALIGNED_MULT)
    assert engine.vix_high == pytest.approx(ConfidenceEngine.VIX_HIGH)


# ── BUG-24: alignment computed from real flow (mirrors Rust direction_for) ─────


@pytest.mark.parametrize(
    "signal_type,expected",
    [
        ("SHORT_COVER", "long"),
        ("PUT_WRITING", "long"),
        ("FII_ACCUMULATION", "long"),
        ("LONG_UNWIND", "short"),
        ("CALL_WRITING", "short"),
        ("FII_CAPITULATION", "short"),
        ("OI_SPIKE", "neutral"),
        ("PCR_EXTREME", "neutral"),
    ],
)
def test_signal_direction_for(signal_type: str, expected: str):
    assert signal_direction_for(signal_type) == expected


def test_fii_aligned_matches_flow_direction():
    assert fii_aligned("long", 5000.0) is True
    assert fii_aligned("long", -5000.0) is False
    assert fii_aligned("short", -5000.0) is True
    assert fii_aligned("short", 5000.0) is False
    assert fii_aligned("neutral", 5000.0) is False  # ambiguous → no boost
    assert fii_aligned("long", 0.0) is False


def test_caller_uses_primitive_to_set_alignment():
    """End-to-end of the BUG-24 fix at the caller layer: a bearish signal with
    aligned (negative) FII flow gets the aligned boost instead of being damped."""
    engine = ConfidenceEngine()
    direction = signal_direction_for("LONG_UNWIND")
    ctx = ConfidenceContext(
        india_vix=16.0,  # neutral band
        fii_net_today=-4000.0,  # bearish flow aligns with LONG_UNWIND
        pcr=1.0,
        days_to_expiry=5,
        signal_direction=direction,
        fii_signal_alignment=fii_aligned(direction, -4000.0),
        pcr_extreme=False,
    )
    assert ctx.fii_signal_alignment is True
    assert engine.compute(50.0, ctx) == pytest.approx(50.0 * 1.15)
