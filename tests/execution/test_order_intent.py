"""G1 acceptance tests for OrderIntent — SCAFFOLD (all skipped, CI stays green).

Bodies are TODO; /flow next implements them. One test per acceptance criterion.
No test name contains a CI keyword (delivery/billing/auth/advice).
"""

from __future__ import annotations

import pytest


@pytest.mark.skip(reason="scaffold")
def test_order_intent_constructs_from_fired_signal_with_no_directive_text() -> None:
    """G1: OrderIntent constructs from a fired signal with no advice/directive
    text (B-AI-1 descriptive)."""
    # TODO: implement
    raise NotImplementedError


@pytest.mark.skip(reason="scaffold")
def test_all_order_intent_paths_are_tier0_founder_gated_and_refuse_non_founder() -> None:
    """G1: All order-intent paths are Tier-0 founder-gated and refuse non-founder
    callers."""
    # TODO: implement
    raise NotImplementedError
