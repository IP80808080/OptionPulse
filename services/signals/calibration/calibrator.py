"""Threshold calibrator (G5 — SCAFFOLD).

Turns historical backtest outcomes (win-rate per signal type) into adjusted
*detection thresholds*. This is an internal optimization loop, NOT a user-facing
scoring path.

================================ COMPLIANCE ================================
HARD BOUNDARY (B-AI-1 + B-CMP-1):

    Win-rate is consumed ONLY inside this calibration layer and is NEVER
    serialized to any user-facing output — not to any user, channel, alert,
    API response, CLI surface, log line that ships off-box, or AI narrative.

    What this layer does:  it nudges the *detection thresholds* a signal must
    clear before it fires (e.g. the OI-spike multiple, the PCR extreme bound).
    What this layer must NEVER do:  surface, return, or re-derive the win-rate,
    accuracy, or expectancy as a number that any downstream consumer can read,
    and it must NOT modify the *surfaced confidence score* (services/signals/
    confidence.py emits that; calibration never touches the emitted float).

    Rationale: SEBI descriptive-only posture (B-AI-1) plus the hard refuse on
    predictive/performance claims (B-CMP-1). A "win-rate" leaking to a user is
    an implicit performance/predictive claim and is categorically prohibited.
===========================================================================

Coordination: the confidence multipliers this layer adjusts will be loaded from
the shared `thresholds.toml` introduced by P5.H2 (see config.py here). Do NOT
duplicate the multiplier constants currently living in
services/signals/confidence.py — they migrate to thresholds.toml in /flow next.
"""

from __future__ import annotations


def calibrate_thresholds(backtest_results):
    """Derive adjusted detection thresholds from backtest outcomes.

    Args:
        backtest_results: per-signal-type historical outcomes from
            services/backtest/engine.py (BacktestEngine.run /
            compute_accuracy_table). The win-rate carried here is INTERNAL ONLY
            and must never be propagated to a return value, log, or store that a
            user-facing surface can read (B-AI-1 + B-CMP-1).

    Returns:
        A mapping of signal_type -> adjusted detection threshold(s). The return
        value MUST contain thresholds only — NEVER the raw win-rate / accuracy /
        expectancy. The surfaced confidence score (confidence.py) is NOT altered
        by this function.

    # TODO: implement
    #   1. Read win-rate per signal_type from backtest_results (internal use only).
    #   2. Load current detection thresholds + confidence multipliers from the
    #      shared thresholds.toml via config.py (coordinate with P5.H2; do not
    #      hardcode and do not duplicate confidence.py constants).
    #   3. Compute adjusted thresholds (move thresholds, NOT surfaced confidence).
    #   4. Append a calibration record to flow.confidence_calibration_history
    #      (db/clickhouse/migrations/005_confidence_calibration.sql) storing ONLY
    #      old_threshold / new_threshold / sample_n / signal_type / calibrated_at.
    #      DO NOT write the win-rate into any column a downstream API can read.
    #   5. Return the thresholds map (no win-rate field).
    """
    raise NotImplementedError("calibrate_thresholds is a scaffold — see G5 / P5.H2")
