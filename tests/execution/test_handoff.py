"""
G2 — broker hand-off acceptance tests (scaffold).

One skipped test per G2 acceptance criterion. These assert the manual-confirm,
Tier-0 founder-only, descriptive-only guarantees of services.execution.broker_handoff
and services.execution.broker_targets. All are `skip`ped until build_handoff and the
per-broker make_ticket pre-fills are implemented.

Guarantees under test:
  - B-CMP-1: OptionPulse NEVER submits an order (manual-confirm only).
  - B-AI-1: hand-off carries no predictive/advice copy.
  - Tier-0 founder-only: no subscriber path.
  - Failover across all 7 brokers; never hardcoded to Kite.
"""

import pytest


@pytest.mark.skip(reason="scaffold — build_handoff not implemented (G2)")
def test_handoff_works_across_all_7_brokers_and_selects_live_session_with_failover_never_kite_only():
    """Hand-off works across all 7 brokers and selects a live session with failover, never hardcoded to Kite."""
    # TODO: implement — assert REGISTRY covers all 7 brokers; selection probes live
    # sessions and fails over in order; no Kite-only constant in the selection path.
    raise NotImplementedError


@pytest.mark.skip(reason="scaffold — build_handoff not implemented (G2)")
def test_no_code_path_submits_an_order_programmatically_manual_confirm_only_b_cmp_1():
    """No code path submits an order programmatically (manual-confirm only — B-CMP-1)."""
    # TODO: implement — assert no place_order/submit/transmit symbol exists in the
    # execution module; build_handoff returns a pre-fill only, never calls a broker
    # order API.
    raise NotImplementedError


@pytest.mark.skip(reason="scaffold — build_handoff not implemented (G2)")
def test_handoff_is_tier_0_founder_only_no_subscriber_path_exists():
    """Hand-off is Tier-0 founder-only; no subscriber path exists."""
    # TODO: implement — assert hand-off is gated to FOUNDER (tier_guard) and that no
    # Tier 1 / Tier 2 caller can reach build_handoff.
    raise NotImplementedError


@pytest.mark.skip(reason="scaffold — build_handoff not implemented (G2)")
def test_handoff_carries_no_predictive_or_advice_copy_b_ai_1():
    """Hand-off carries no predictive/advice copy (B-AI-1)."""
    # TODO: implement — assert the hand-off object holds mechanical order params only
    # (symbol/side/qty/price-type), no narrative/rationale/target/stop; advice-filter clean.
    raise NotImplementedError
