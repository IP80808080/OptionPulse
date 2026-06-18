"""refreshers — per-broker auth flows, registered by broker name.

Each maps to its TokenSpec.refresher_key. Building a refresher never touches the
network or an SDK; the work happens in `refresh()`/`validate()`, which are
SDK-absent safe (return RefreshResult.sdk_absent rather than raising).
"""

from __future__ import annotations

from ..specs import BROKER_SPECS, TokenSpec
from .alice import AliceRefresher
from .angel import AngelRefresher
from .base import BaseRefresher, CredentialError, RefreshResult, TransientError
from .dhan import DhanRefresher
from .fyers import FyersRefresher
from .kite import KiteRefresher
from .shoonya import ShoonyaRefresher
from .upstox import UpstoxRefresher

_CLASSES: dict[str, type[BaseRefresher]] = {
    "kite": KiteRefresher,
    "upstox": UpstoxRefresher,
    "angel": AngelRefresher,
    "shoonya": ShoonyaRefresher,
    "dhan": DhanRefresher,
    "fyers": FyersRefresher,
    "alice": AliceRefresher,
}


def build_refreshers(specs: dict[str, TokenSpec] | None = None) -> dict[str, BaseRefresher]:
    specs = specs or BROKER_SPECS
    out: dict[str, BaseRefresher] = {}
    for broker, spec in specs.items():
        cls = _CLASSES[spec.refresher_key]
        out[broker] = cls(spec)
    return out


__all__ = [
    "BaseRefresher",
    "CredentialError",
    "RefreshResult",
    "TransientError",
    "build_refreshers",
]

# Drift guard: every spec has a refresher class.
assert set(_CLASSES) >= {s.refresher_key for s in BROKER_SPECS.values()}
