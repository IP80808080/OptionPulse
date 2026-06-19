"""Confidence calibration layer (G5 — SCAFFOLD).

Internal-only: derives detection-threshold adjustments from backtest win-rate.

HARD COMPLIANCE BOUNDARY (B-AI-1 + B-CMP-1):
    Win-rate (and any accuracy/expectancy derivative) is consumed ONLY inside this
    package. It is NEVER serialized to any user / channel / alert / API / CLI /
    narrative surface. This layer adjusts *detection thresholds*; it does NOT
    produce or alter the surfaced confidence score.

# TODO: implement (P5 / coordinate with P5.H2 thresholds.toml)
"""
