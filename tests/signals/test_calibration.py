"""G5 acceptance tests — confidence calibration layer (SCAFFOLD).

One skipped test per G5 acceptance criterion. Each is named after the criterion it
guards. `# TODO: implement` once services/signals/calibration/ is built and the
ADR locking "win-rate never leaves the calibration layer" is Accepted.
"""

import pytest


@pytest.mark.skip(reason="G5 scaffold — TODO: implement")
def test_win_rate_consumed_only_inside_calibration_layer_never_serialized():
    """G5: Win-rate is consumed only inside the calibration layer and never
    serialized to any user-facing output (B-AI-1 / B-CMP-1).

    The headline compliance test. Assert that win-rate NEVER appears in any
    serialized output: drive calibrate_thresholds() with a backtest result whose
    win-rate is a recognizable sentinel value, then assert that sentinel does NOT
    appear in the returned thresholds map, in the row written to
    flow.confidence_calibration_history, or in any string/JSON serialization of
    either. Also assert no `win_rate` / `accuracy` / `expectancy` key exists on
    any returned/stored object.
    """
    # TODO: implement — assert win-rate sentinel absent from every serialized form.
    raise NotImplementedError


@pytest.mark.skip(reason="G5 scaffold — TODO: implement")
def test_calibration_adjusts_detection_thresholds_not_surfaced_confidence():
    """G5: Calibration adjusts detection thresholds, not surfaced confidence scores.

    Assert calibrate_thresholds() changes detection thresholds and does NOT alter
    the surfaced confidence score produced by services/signals/confidence.py
    (ConfidenceEngine.compute output is unaffected by a calibration run).
    """
    # TODO: implement
    raise NotImplementedError


@pytest.mark.skip(reason="G5 scaffold — TODO: implement")
def test_confidence_multipliers_load_from_config_not_python_constants():
    """G5: Confidence multipliers load from config (shared thresholds.toml), not
    Python constants.

    Assert config.load_confidence_multipliers() sources values from thresholds.toml
    (P5.H2) rather than hardcoded constants — e.g. overriding the toml changes the
    loaded multipliers, and no multiplier is duplicated from confidence.py.
    """
    # TODO: implement (coordinate with P5.H2 thresholds.toml)
    raise NotImplementedError


@pytest.mark.skip(reason="G5 scaffold — TODO: implement")
def test_confidence_calibration_history_is_append_only():
    """G5: confidence_calibration_history is append-only (B-CMP-2).

    Assert recalibration writes a NEW row (never UPDATE/DELETE), the active
    threshold is the latest row per signal_type, and prior rows are preserved
    (full auditable history; plain MergeTree, not ReplacingMergeTree).
    """
    # TODO: implement
    raise NotImplementedError
