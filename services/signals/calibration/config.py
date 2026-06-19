"""Calibration / confidence config loader (P5.H2 — single source of truth).

Loads the confidence multipliers + detection thresholds from the shared
`services/classifier/config/thresholds.toml` — the SAME file the Rust classifier
reads (config.rs) — so the Rust classifier, the Python confidence engine and the
backtest never drift apart. Tune the numbers in the toml, not in code.

The loader is best-effort and never raises into the hot path:
  * `tomllib` (Python 3.11+) is used when available, else `tomli`, else the
    caller falls back to its in-code defaults (which equal the committed toml).
  * A missing / malformed file returns ``{}`` so the caller uses defaults —
    mirroring the Rust `Thresholds::load` "never refuse to start over config".

COMPLIANCE: config carries thresholds + multipliers only. No win-rate, accuracy,
or performance value is ever a config key, and nothing here is serialized to a
user-facing surface (B-AI-1 + B-CMP-1).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

# `services/signals/calibration/config.py` → parents[2] == `services/`.
_DEFAULT_THRESHOLDS_PATH = (
    Path(__file__).resolve().parents[2] / "classifier" / "config" / "thresholds.toml"
)


def _thresholds_path() -> Path:
    """Resolve the toml path; `THRESHOLDS_PATH` env overrides the default."""
    override = os.environ.get("THRESHOLDS_PATH")
    return Path(override) if override else _DEFAULT_THRESHOLDS_PATH


def _load_toml() -> dict[str, Any]:
    """Parse the shared thresholds.toml. Returns ``{}`` on any failure so the
    caller falls back to its defaults (graceful degradation, like the Rust side)."""
    try:
        import tomllib  # Python 3.11+
    except ModuleNotFoundError:  # pragma: no cover - exercised only on <3.11
        try:
            import tomli as tomllib  # type: ignore[no-redef]
        except ModuleNotFoundError:
            return {}
    path = _thresholds_path()
    try:
        with open(path, "rb") as fh:
            return tomllib.load(fh)
    except (OSError, ValueError):
        return {}


def load_confidence_multipliers() -> dict[str, Any]:
    """Return the `[confidence]` section from the shared thresholds.toml.

    The single read path for the confidence multipliers (G5 acceptance criterion:
    multipliers come from config, not duplicated Python constants). Returns an
    empty dict when the file/section is absent — the caller then uses its
    in-code defaults, which match the committed toml.
    """
    section = _load_toml().get("confidence", {})
    return section if isinstance(section, dict) else {}


def load_detection_thresholds() -> dict[str, Any]:
    """Return the full parsed thresholds.toml (detection sections + version).

    Used by the calibrator (P5.G5) and the backtest engine so detection
    thresholds (OI spike ratio, PCR bands, …) come from the same file the Rust
    classifier reads. Returns ``{}`` when unavailable.
    """
    return _load_toml()


def config_version() -> int:
    """The thresholds.toml `version` (config-drift counter; default 1)."""
    raw = _load_toml().get("version", 1)
    try:
        return int(raw)
    except (TypeError, ValueError):
        return 1
