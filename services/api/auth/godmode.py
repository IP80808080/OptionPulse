"""
Founder god-mode access helper (G6) — built ON TOP of TierGuard.

This module is a THIN convenience layer over the existing access layer
(`TierGuard` + `FOUNDER_USER_IDS`). It does NOT replace, fork, or weaken
`tier_guard.py`; it composes it. The single source of founder identity remains
`FOUNDER_USER_IDS` (B-SEC-1 — configurable, never hardcoded).

Founder entitlement (Tier 0):
  • The founder receives FULL Tier-0 access — all 25 signal types, all 7 broker
    feeds, NSE/BSE hidden JSON, MCX, alt data — through the SAME access-layer code
    in BOTH the deployed runtime AND the local founder run path. There is one code
    path; the runtime (deployed vs local) does not change the grant. "Local" is not
    a special bypass — it resolves the founder identity identically.

Hard boundaries this module MUST honour (these are not optional):
  • B-DATA-1 (subscriber delivery): God-mode is a FOUNDER read/access privilege
    ONLY. It MUST NOT bypass `PAID_CLEARED_SOURCES` when data is delivered to a
    PAID subscriber. Founder access to a source never relaxes the cleared-source
    allowlist on the subscriber-delivery path. The two concerns are orthogonal and
    must stay so.
  • B-DATA-1 (ToS): NOTHING in this module — code, docstring, comment, or returned
    string — asserts or implies that the founder is exempt from, immune to, or
    above broker / NSE / exchange Terms of Service. ToS applies to every account,
    founder included. Do not write such a claim here or anywhere.
  • B-CMP-3 (fail-closed): A non-founder caller can NEVER obtain god-mode. Resolution
    fails CLOSED — any error, unknown identity, or non-founder tier yields False /
    no grant. We never grant on doubt.

# TODO: implement
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)


def is_founder(user_id, tier_guard) -> bool:
    """Return True iff `user_id` resolves to the founder via the EXISTING TierGuard.

    Delegates to `TierGuard.get_user_tier` (single source of truth) and checks for
    the 'founder' tier. Fails CLOSED on any error or non-founder identity (B-CMP-3).

    MUST NOT re-implement founder-id parsing — it reads through TierGuard so the
    FOUNDER_USER_IDS env var stays the one identity source (B-SEC-1).
    """
    # TODO: implement — return tier_guard.get_user_tier(user_id) == "founder",
    #       wrapped so any exception returns False (fail-closed, B-CMP-3).
    raise NotImplementedError


def grant_godmode_access(user_id, tier_guard) -> bool:
    """Grant full Tier-0 god-mode access to the founder; refuse everyone else.

    Same code path for deployed and local runtimes (G6 criterion 1). Returns the
    access decision; callers gate read/access on it. This is an ACCESS grant only —
    it does NOT touch the subscriber-delivery path and therefore CANNOT and MUST NOT
    relax `PAID_CLEARED_SOURCES` (B-DATA-1).

    Fails CLOSED for non-founders (B-CMP-3).
    """
    # TODO: implement — if not is_founder(...): return False; else grant Tier-0.
    raise NotImplementedError
