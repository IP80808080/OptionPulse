"""
Unit tests for P3.5 — TierGuard + TierChangeAuditor (services/api/auth/tier_guard.py).

CI: the `-k auth` job has no fastapi and no pytest-asyncio. TierGuard's decision
logic is pure/sync and carries no fastapi import (require_tier lazy-imports it), so
these run in CI. `tests/auth/__init__.py` makes "auth" a parent keyword so `-k auth`
collects this module.

Covers the acceptance criteria: founder id always 'founder'; trial_expired when
trial_expires_at past; lapsed-subscription downgrade; can_access_signal across all
25 signal types × 3 tiers; meets_tier ordering; append-only tier-change audit.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from services.api.auth.tier_guard import (
    ALLOWED_SIGNAL_TYPES,
    TRIAL_INDICES,
    TRIAL_SIGNAL_TYPES,
    TierChangeAuditor,
    TierGuard,
)

ALL_25_SIGNALS = [
    "OI_SPIKE", "OI_VELOCITY", "OI_DRAIN", "PCR_EXTREME", "PCR_TREND", "SWEEP",
    "BLOCK_DEAL", "BULK_DEAL", "GEX_FLIP", "GEX_EXTREME", "MAX_PAIN_DIVERGENCE",
    "INDIA_VIX_SPIKE", "INDIA_VIX_THRESHOLD", "IV_PERCENTILE_EXTREME", "PUT_WRITING",
    "CALL_WRITING", "SHORT_COVER", "LONG_UNWIND", "FII_CAPITULATION",
    "FII_ACCUMULATION", "INSIDER_BUY", "DELIVERY_SPIKE", "SECTOR_ROTATION",
    "EXPIRY_SETUP", "YOUTUBE_SENTIMENT",
]


# ── fake DB (resolves rows by SQL so multi-query flows work) ──────────────────────

class _FakeCursor:
    def __init__(self, user_row, sub_row):
        self._user_row = user_row
        self._sub_row = sub_row
        self._last = None
        self.executed: list[str] = []

    def execute(self, sql, params=None):
        self.executed.append(sql)
        if "FROM users" in sql:
            self._last = self._user_row
        elif "FROM subscriptions" in sql:
            self._last = self._sub_row
        else:
            self._last = None

    def fetchone(self):
        return self._last


class _FakeConn:
    def __init__(self, user_row=None, sub_row=None):
        self.cur = _FakeCursor(user_row, sub_row)
        self.committed = False

    def cursor(self):
        return self.cur

    def commit(self):
        self.committed = True


def _past():
    return datetime.now(timezone.utc) - timedelta(days=8)


def _future():
    return datetime.now(timezone.utc) + timedelta(days=2)


# ── get_user_tier ─────────────────────────────────────────────────────────────────

def test_founder_id_always_founder_regardless_of_db(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")
    guard = TierGuard(_FakeConn(user_row=("trial", _past())))  # DB says expired trial
    assert guard.get_user_tier(1) == "founder"
    assert guard.get_user_tier("1") == "founder"


def test_founder_ids_are_env_configurable(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "alice,bob")
    guard = TierGuard(_FakeConn(user_row=("trial", _future())))
    assert guard.get_user_tier("bob") == "founder"
    assert guard.get_user_tier("1") == "trial"  # no longer founder


def test_trial_expired_when_expiry_in_past(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")
    guard = TierGuard(_FakeConn(user_row=("trial", _past())))
    assert guard.get_user_tier("u-trial") == "trial_expired"


def test_trial_active_when_expiry_future(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")
    guard = TierGuard(_FakeConn(user_row=("trial", _future())))
    assert guard.get_user_tier("u-trial") == "trial"


def test_paid_with_active_subscription(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")
    guard = TierGuard(_FakeConn(user_row=("paid", None), sub_row=(1,)))
    assert guard.get_user_tier("u-paid") == "paid"


def test_paid_lapsed_subscription_downgrades_to_trial(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")
    guard = TierGuard(_FakeConn(user_row=("paid", None), sub_row=None))
    assert guard.get_user_tier("u-paid") == "trial"


def test_unknown_user_fails_closed(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")
    guard = TierGuard(_FakeConn(user_row=None))
    assert guard.get_user_tier("ghost") == "trial_expired"


def test_db_error_fails_closed(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")

    class _Boom:
        def cursor(self):
            raise RuntimeError("db down")

    guard = TierGuard(_Boom())
    assert guard.get_user_tier("u-paid") == "trial_expired"


# ── meets_tier ────────────────────────────────────────────────────────────────────

def test_meets_tier_ordering():
    guard = TierGuard(_FakeConn())
    assert guard.meets_tier("founder", "paid") is True
    assert guard.meets_tier("paid", "paid") is True
    assert guard.meets_tier("trial", "paid") is False
    assert guard.meets_tier("paid", "trial") is True
    assert guard.meets_tier("trial", "trial") is True
    assert guard.meets_tier("trial_expired", "trial") is False


# ── can_access_signal ─────────────────────────────────────────────────────────────

def _sig(signal_type, confidence=70, tier_min=1, underlying="NIFTY"):
    return {
        "signal_type": signal_type,
        "confidence": confidence,
        "tier_min": tier_min,
        "underlying_index": underlying,
    }


def test_paid_below_confidence_floor_denied(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")
    guard = TierGuard(_FakeConn(user_row=("paid", None), sub_row=(1,)))
    assert guard.can_access_signal("u-paid", _sig("OI_SPIKE", confidence=55)) is False
    assert guard.can_access_signal("u-paid", _sig("OI_SPIKE", confidence=60)) is True


def test_trial_youtube_sentiment_denied(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")
    guard = TierGuard(_FakeConn(user_row=("trial", _future())))
    assert guard.can_access_signal(
        "u-trial", _sig("YOUTUBE_SENTIMENT", confidence=95, tier_min=2)
    ) is False


def test_trial_non_index_denied(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")
    guard = TierGuard(_FakeConn(user_row=("trial", _future())))
    sig = _sig("OI_SPIKE", confidence=85, tier_min=2, underlying="RELIANCE")
    assert guard.can_access_signal("u-trial", sig) is False


def test_trial_index_signal_allowed(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")
    guard = TierGuard(_FakeConn(user_row=("trial", _future())))
    sig = _sig("OI_SPIKE", confidence=85, tier_min=2, underlying="BANKNIFTY")
    assert guard.can_access_signal("u-trial", sig) is True


def test_can_access_signal_all_25_x_3_tiers(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")
    for st in ALL_25_SIGNALS:
        # founder — always allowed
        founder = TierGuard(_FakeConn(user_row=("paid", None), sub_row=(1,)))
        assert founder.can_access_signal("1", _sig(st)) is True, st

        # paid — allowed iff in the paid allowlist (conf 70, tier_min 1)
        paid = TierGuard(_FakeConn(user_row=("paid", None), sub_row=(1,)))
        expect_paid = st in ALLOWED_SIGNAL_TYPES
        assert paid.can_access_signal("u-paid", _sig(st)) is expect_paid, st

        # trial — allowed iff in the trial set, index, conf>=80, tier_min<=2
        trial = TierGuard(_FakeConn(user_row=("trial", _future())))
        expect_trial = st in TRIAL_SIGNAL_TYPES
        got = trial.can_access_signal(
            "u-trial", _sig(st, confidence=85, tier_min=2, underlying="NIFTY")
        )
        assert got is expect_trial, st


def test_trial_set_is_subset_of_paid_allowlist():
    # every trial-eligible signal is also paid-eligible, and on an index
    assert TRIAL_SIGNAL_TYPES <= ALLOWED_SIGNAL_TYPES
    assert TRIAL_INDICES == {"NIFTY", "BANKNIFTY"}


# ── BUG-20/21 tier_min no-leak (both directions) ──────────────────────────────────


def test_founder_only_tier_min_never_leaks_to_public_tiers(monkeypatch):
    """A founder-only signal (tier_min=0) must NEVER reach paid or trial — even when it is
    a paid-allowlist type at high confidence. This is the leak the inverted `<=` allowed."""
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")
    # OI_SPIKE is in the paid allowlist; a *strong* one is tier_min=0 (founder edge).
    founder_edge = _sig("OI_SPIKE", confidence=90, tier_min=0, underlying="NIFTY")

    paid = TierGuard(_FakeConn(user_row=("paid", None), sub_row=(1,)))
    assert paid.can_access_signal("u-paid", founder_edge) is False

    trial = TierGuard(_FakeConn(user_row=("trial", _future())))
    assert trial.can_access_signal("u-trial", founder_edge) is False
    # trial must also not see PAID-grade (tier_min=1) signals.
    paid_grade = _sig("OI_SPIKE", confidence=90, tier_min=1, underlying="NIFTY")
    assert trial.can_access_signal("u-trial", paid_grade) is False


def test_paid_receives_trial_grade_signals(monkeypatch):
    """paid must get everything it is entitled to — including trial-grade (tier_min=2)
    paid-allowlist signals (paid ⊇ trial). The old `> 1`/`<= 1` wrongly dropped these."""
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")
    paid = TierGuard(_FakeConn(user_row=("paid", None), sub_row=(1,)))
    trial_grade = _sig("OI_SPIKE", confidence=85, tier_min=2, underlying="NIFTY")
    assert paid.can_access_signal("u-paid", trial_grade) is True


def test_missing_tier_min_fails_closed_for_public_tiers(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")
    no_tier_min = {"signal_type": "OI_SPIKE", "confidence": 90, "underlying_index": "NIFTY"}
    paid = TierGuard(_FakeConn(user_row=("paid", None), sub_row=(1,)))
    assert paid.can_access_signal("u-paid", no_tier_min) is False


# ── TierChangeAuditor (B-CMP-2 append-only) ───────────────────────────────────────

def test_record_tier_change_inserts_into_audit_log():
    conn = _FakeConn()
    TierChangeAuditor(conn).record_tier_change("u-1", "trial", "paid", "payment_captured")
    stmts = conn.cur.executed
    assert any("audit_log" in s for s in stmts)
    for s in stmts:
        if "audit_log" in s:
            assert s.strip().upper().startswith("INSERT"), s
    assert conn.committed is True


def test_tier_change_auditor_has_no_mutating_methods():
    """B-CMP-2: no update/delete path on the auditor."""
    forbidden = ("update", "delete", "remove", "truncate", "modify")
    bad = [
        m for m in dir(TierChangeAuditor)
        if not m.startswith("_") and any(w in m.lower() for w in forbidden)
    ]
    assert bad == []
