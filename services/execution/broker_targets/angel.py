"""
angel target — Angel One SmartAPI manual-confirm ticket pre-fill.

Builds a *pre-fill* payload only. OptionPulse NEVER submits an order (B-CMP-1,
manual-confirm only) — the founder confirms inside the Angel One app. Tier-0
founder-only; no subscriber path. No predictive/advice copy (B-AI-1).
"""

from __future__ import annotations

from typing import Any, Dict


def make_ticket(intent: Any) -> Dict[str, Any]:
    """Return an Angel One pre-fill payload for the given order intent.

    Mechanical order parameters only (symbol/side/qty/price-type). Never submits.

    # TODO: implement
    """
    raise NotImplementedError("angel.make_ticket pre-fill not implemented")
