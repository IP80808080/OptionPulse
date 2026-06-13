#!/usr/bin/env python3
"""SEBI advice-filter CI gate (P2.5) — the unbypassable B-AI-1 check.

Generates the deterministic narrative for *every* signal type via the live
``NarrativeEngine`` template path and runs each through the ``AdviceFilter``.
Exits non-zero (failing the Gitea Actions job, blocking merge) if any generated
narrative trips a banned pattern — so a directive phrase can never reach a
delivery surface, by construction rather than by review.

Stdlib only: importing ``narrative``/``advice_filter`` pulls no third-party
deps (aiohttp is imported lazily inside the Ollama path, never reached here).

Run from anywhere::

    python3 ci/advice_filter_ci.py
"""

from __future__ import annotations

import os
import sys
import types

# Make the repo root importable regardless of CWD (the script lives in ci/).
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from services.enrichment.advice_filter import AdviceFilter  # noqa: E402
from services.enrichment.narrative import NarrativeEngine  # noqa: E402


def mock_enriched_event(signal_type: str) -> types.SimpleNamespace:
    """A fully-populated stand-in EnrichedEvent so every template fills with
    realistic numbers (mirrors the shape produced by IndianContextEnricher)."""
    base = {
        "signal_type": signal_type,
        "symbol": "RELIANCE",
        "underlying_index": "NIFTY",
        "strike": 18000.0,
        "option_type": "CE",
        "expiry_series": "weekly",
        "oi_change": 4_520_000,
        "oi_5d_avg": 910_000,
        "pcr": 0.58,
        "iv_rank": 82.0,
        "india_vix": 16.2,
        "fii_net_today": -3_200.0,
        "max_pain": 17_900.0,
        "gex_total": -1_200_000.0,
        "notional_inr": 120_000_000.0,
        "volume": 5_000_000,
        "quantity": 50_000,
        "price": 245.5,
        "last_price": 245.5,
        "days_to_expiry": 2,
        "prev_pcr": 0.95,
        "window_min": 25,
        "strikes_count": 5,
        "gamma_flip_strike": 17_950.0,
        "gex_rank": 97.0,
        "delivery_pct": 72.5,
        "delivery_30d_avg": 35.0,
        "divergence_points": 100.0,
        "delta_pct": 12.3,
        "prev_vix": 14.4,
        "threshold": 20.0,
        "premium": 245.5,
        "oi": 4_700_000,
        "total_ce_oi": 8_200_000,
        "total_pe_oi": 4_900_000,
        "oi_delta_rate": 120_000,
        "sell_sector": "IT",
        "buy_sector": "Banks",
        "sell_net": -1_500.0,
        "buy_net": 2_200.0,
        "insider_name": "R Sharma",
        "category": "promoter",
        "deal_date": "2026-06-12",
        "dii_net_today": 2_100.0,
        "channel": "ET_NOW",
        "ts": "00:14:22",
        "text_snippet": "RELIANCE OI rose with volume in the morning session",
        "ticker": "RELIANCE",
        "pct_traded": 0.82,
    }
    return types.SimpleNamespace(
        base=base,
        india_vix_at_signal=16.2,
        nifty_level_at_signal=18_050.0,
        pcr_at_signal=0.58,
        fii_net_today=-3_200.0,
        max_pain_at_signal=17_900.0,
        iv_rank_at_signal=82.0,
        delivery_pct_30d_avg=35.0,
    )


def main() -> int:
    flt = AdviceFilter()
    engine = NarrativeEngine()
    failed: list[tuple[str, str, list[str]]] = []

    # Validate the RAW filled template, not fill_template()'s output:
    # fill_template() self-sanitizes (it returns a minimal safe fallback when its
    # own result trips the filter), which is correct at runtime but would mask a
    # directive template here. The gate's job is to catch a bad template at dev
    # time so it gets fixed — not silently fallback-masked forever.
    for signal_type, template in engine.DETERMINISTIC_TEMPLATES.items():
        ev = mock_enriched_event(signal_type)
        try:
            narrative = template.format(**engine._build_fill(ev, ev.base))
        except (KeyError, ValueError, IndexError) as exc:
            failed.append((signal_type, f"<template failed to render: {exc!r}>", ["<render-error>"]))
            continue
        if not flt.is_safe(narrative):
            failed.append((signal_type, narrative, flt.which_banned(narrative)))

    if failed:
        print("ADVICE-FILTER GATE FAILED (B-AI-1) — directive language in a narrative:")
        for sig, narr, banned in failed:
            print(f"FAIL: {sig}")
            print(f"  Narrative: {narr}")
            print(f"  Banned:    {banned}")
        return 1

    n = len(engine.DETERMINISTIC_TEMPLATES)
    print(f"OK: all {n} signal-type narratives passed the advice filter (B-AI-1).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
