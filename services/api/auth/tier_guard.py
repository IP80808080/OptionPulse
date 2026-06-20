"""
TierGuard — the three-tier access layer (B-CMP-3) + TierChangeAuditor (B-CMP-2).

Classifies every user as founder / paid / trial / trial_expired and gates signal
delivery, API access, and data timeliness at the application boundary. This is the
load-bearing B-CMP-3 enforcement point — no user receives paid-tier data without an
active paid subscription, and the gate fails CLOSED on any error (mirrors
`billing/gating.py::SubscriberGate`).

Boundary conditions (boundary-guardian, P3.5):
  • B-SEC-1: founder ids are NOT hardcoded in source — they come from the
    `FOUNDER_USER_IDS` env var (comma-separated; default "1"), so the access grant
    is a configurable runtime value, never a baked-in identity.
  • B-CMP-2: tier changes are written INSERT-only through the EXISTING
    `ComplianceStore.audit()` (audit_log is append-only). No new column, no ad-hoc
    DDL — `old_tier`/`new_tier`/`reason` go into the existing `details` JSONB.
  • B-DATA-1: the paid signal-type allowlist is IMPORTED from the paid emailer, not
    duplicated, so the cleared-signal set stays single-sourced.

Schema note: the real schema is `users(user_id TEXT PK, tier, trial_expires_at)`
(not the spec's `users(id BIGINT)`), and `trial_expired` is a DERIVED runtime state
— the `003` CHECK only allows founder/paid/trial in the DB. Queries use psycopg2
`%s` placeholders (sync), consistent with `SubscriberGate`/`SessionStore`.

`require_tier` lazy-imports fastapi so this module stays import-clean in the auth CI
image (which has no fastapi); the pure decision logic (`meets_tier`,
`can_access_signal`, `get_user_tier`) carries no web dependency and is unit-tested
directly.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

from services.delivery.email.paid_alert_emailer import ALLOWED_SIGNAL_TYPES

log = logging.getLogger(__name__)

# Trial users get a tiny EOD subset on the index majors only.
TRIAL_SIGNAL_TYPES = {"OI_SPIKE", "PCR_EXTREME", "FII_CAPITULATION", "BULK_DEAL"}
TRIAL_INDICES = {"NIFTY", "BANKNIFTY"}

PAID_MIN_CONFIDENCE = 60.0
TRIAL_MIN_CONFIDENCE = 80.0

# Lower number = more privileged. trial_expired is a derived "no access" state.
TIER_ORDER = {"founder": 0, "paid": 1, "trial": 2, "trial_expired": 3}


def _founder_ids() -> set[str]:
    """Founder ids from FOUNDER_USER_IDS (B-SEC-1 — configurable, not hardcoded)."""
    raw = os.environ.get("FOUNDER_USER_IDS", "1")
    return {p.strip() for p in raw.split(",") if p.strip()}


class TierGuard:

    def __init__(self, db_conn) -> None:
        self._db = db_conn

    # ── tier resolution ─────────────────────────────────────────────────────────

    def get_user_tier(self, user_id) -> str:
        """Return 'founder' | 'paid' | 'trial' | 'trial_expired'. Fails closed."""
        if str(user_id) in _founder_ids():
            return "founder"
        try:
            row = self._query_user(user_id)
            if row is None:
                return "trial_expired"  # unknown user → no access
            tier, trial_expires_at = row[0], row[1]
            if tier == "founder":
                return "founder"
            if tier == "paid":
                # a lapsed subscription downgrades to trial (B-CMP-3)
                return "paid" if self._has_active_subscription(user_id) else "trial"
            if tier == "trial":
                if self._is_expired(trial_expires_at):
                    return "trial_expired"
                return "trial"
            return "trial_expired"  # unknown DB tier → fail closed
        except Exception as exc:
            log.error("tier resolution failed  user=%s  err=%s", user_id, exc)
            return "trial_expired"  # never grant access on error

    def meets_tier(self, user_tier: str, min_tier: str) -> bool:
        """True if user_tier is at least as privileged as min_tier."""
        return TIER_ORDER.get(user_tier, 99) <= TIER_ORDER.get(min_tier, 0)

    # ── signal-level gating ─────────────────────────────────────────────────────

    def can_access_signal(self, user_id, signal: dict) -> bool:
        """Per-signal gate. Operates on the flattened flow.enriched event dict.

        BUG-20/21 (tier_min direction): `tier_min` is the BROADEST tier a signal may reach
        — 0 = FOUNDER-only (the premium/raw edge, e.g. a strong OI_SPIKE base>70), 1 = PAID
        and broader, 2 = TRIAL and broader (ARCHITECTURE.md §classifier; signals.rs). A user
        of privilege index `u` (founder 0 < paid 1 < trial 2) may see a signal iff
        `tier_min >= u`. The previous `tier_min <= u` was INVERTED — it let a founder-only
        (tier_min=0) signal reach paid/trial whenever the signal_type/confidence sub-checks
        happened to pass (a B-CMP-3 leak of the founder edge). It now fails closed: a
        founder-only signal can never reach a public tier.
        """
        tier = self.get_user_tier(user_id)
        if tier == "founder":
            return True
        tier_min = signal.get("tier_min", -1)  # missing → fail closed (no public access)
        confidence = signal.get("confidence") or 0
        signal_type = signal.get("signal_type", "")
        if tier == "paid":
            return (
                tier_min >= 1
                and confidence >= PAID_MIN_CONFIDENCE
                and signal_type in ALLOWED_SIGNAL_TYPES
            )
        if tier == "trial":
            return (
                tier_min >= 2
                and confidence >= TRIAL_MIN_CONFIDENCE
                and signal_type in TRIAL_SIGNAL_TYPES
                and signal.get("underlying_index", "") in TRIAL_INDICES
            )
        return False  # trial_expired

    # ── route-level gating (FastAPI) ────────────────────────────────────────────

    def require_tier(self, min_tier: str, get_current_user):
        """Return a FastAPI dependency that 403s when the user is below min_tier."""
        from fastapi import Depends, HTTPException  # lazy: fastapi absent in CI

        def dependency(current_user=Depends(get_current_user)):
            user_tier = self.get_user_tier(current_user.user_id)
            if not self.meets_tier(user_tier, min_tier):
                raise HTTPException(
                    status_code=403, detail=f"Requires {min_tier} tier"
                )
            return current_user

        return dependency

    # ── helpers ─────────────────────────────────────────────────────────────────

    @staticmethod
    def _is_expired(trial_expires_at) -> bool:
        if trial_expires_at is None:
            return False
        exp = trial_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        return exp < datetime.now(timezone.utc)

    def _query_user(self, user_id):
        cur = self._db.cursor()
        cur.execute(
            "SELECT tier, trial_expires_at FROM users WHERE user_id = %s",
            (user_id,),
        )
        return cur.fetchone()

    def _has_active_subscription(self, user_id) -> bool:
        cur = self._db.cursor()
        cur.execute(
            "SELECT 1 FROM subscriptions WHERE user_id = %s AND status = 'active' LIMIT 1",
            (user_id,),
        )
        return cur.fetchone() is not None


class TierChangeAuditor:
    """Append-only tier-change recorder (B-CMP-2). Delegates to ComplianceStore."""

    def __init__(self, db_conn) -> None:
        from services.api.billing.persistence import ComplianceStore

        self._store = ComplianceStore(db_conn)

    def record_tier_change(
        self, user_id, old_tier: str, new_tier: str, reason: str, actor: str = "system"
    ) -> None:
        # INSERT only — never UPDATE/DELETE. old/new/reason live in details JSONB.
        self._store.audit(
            "tier_change",
            user_id=str(user_id),
            actor=actor,
            details={"old_tier": old_tier, "new_tier": new_tier, "reason": reason},
        )
