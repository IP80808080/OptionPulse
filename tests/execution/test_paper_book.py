"""G1 acceptance tests for PaperBook ledger — SCAFFOLD (all skipped, CI green).

Bodies are TODO; /flow next implements them. One test per acceptance criterion.
No test name contains a CI keyword (delivery/billing/auth/advice).
"""

from __future__ import annotations

import pytest


@pytest.mark.skip(reason="scaffold")
def test_paper_simulator_records_fills_and_pnl_without_placing_any_real_order() -> None:
    """G1: Paper simulator records fills+P&L without placing any real order."""
    # TODO: implement
    raise NotImplementedError


@pytest.mark.skip(reason="scaffold")
def test_order_intent_log_is_append_only() -> None:
    """G1: order_intent_log is append-only (B-CMP-2) — no UPDATE/DELETE/TRUNCATE."""
    # TODO: implement
    raise NotImplementedError
