"""
Tests for TrialOnboarding (TRIAL.1) — covers the boundary-guardian conditions.

No fastapi here (the router is tested separately behind importorskip), so this
module runs locally and imports cleanly in the `-k` CI jobs. Coverage: trial user
created at tier='trial' with a 7-day expiry (B-CMP-3); the 'trial_started' write
goes through ComplianceStore.audit INSERT-only (B-CMP-2, Condition 1); duplicate
email → ValueError (no second user); compute_signals_missed excludes trial-visible
alerts and carries NO numeric market-data fields (B-CMP-3, Condition 2); the Day-5
email body passes the advice-filter and ships (B-AI-1, Condition 3).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from services.enrichment.advice_filter import FILTER
from services.onboarding.trial_onboarding import TRIAL_LIST_ID, TrialOnboarding

NOW = datetime(2026, 6, 16, 9, 0, tzinfo=timezone.utc)


class _Cur:
    def __init__(self, db) -> None:
        self._db = db
        self._fetch = None

    def execute(self, sql, params=None):
        s = " ".join(sql.split())
        if s.startswith("SELECT user_id FROM users WHERE email"):
            self._fetch = self._db.existing_email
        elif s.startswith("INSERT INTO users"):
            self._db.inserted_users.append(params)
        elif s.startswith("SELECT user_id, email, username, trial_expires_at FROM users WHERE user_id"):
            self._fetch = self._db.user_row

    def fetchone(self):
        return self._fetch


class _Pg:
    def __init__(self, existing_email=None, user_row=None) -> None:
        self.existing_email = existing_email
        self.user_row = user_row
        self.inserted_users = []

    def cursor(self):
        return _Cur(self)

    def commit(self):
        pass


class _Audit:
    def __init__(self) -> None:
        self.calls = []

    def audit(self, action, user_id="", actor="system", details=None):
        self.calls.append({"action": action, "user_id": user_id, "actor": actor, "details": details})


class _Listmonk:
    def __init__(self) -> None:
        self.added = []
        self.sent = []

    def add_subscriber(self, email, name, list_ids):
        self.added.append((email, name, list_ids))
        return 1

    def send_transactional(self, email, template_id, data):
        self.sent.append((email, template_id, data))
        return True


def _ob(existing_email=None, user_row=None):
    pg = _Pg(existing_email=existing_email, user_row=user_row)
    audit = _Audit()
    listmonk = _Listmonk()
    ob = TrialOnboarding(listmonk, pg, audit)
    return ob, pg, audit, listmonk


def _user_row(email="asha@example.com", name="Asha", expires=None):
    return ("trial_x", email, name, expires or (NOW + timedelta(days=7)))


# ── signup creates a trial user ───────────────────────────────────────────────


def test_onboard_creates_trial_user_with_7_day_expiry():
    ob, pg, _, listmonk = _ob(user_row=_user_row())
    result = ob.onboard_new_user("asha@example.com", "Asha", now=NOW)

    assert result["user_id"].startswith("trial_")
    assert result["trial_expires"] == NOW + timedelta(days=7)
    # INSERT params: (user_id, email, username, trial_started_at, trial_expires_at)
    params = pg.inserted_users[0]
    assert params[1] == "asha@example.com" and params[2] == "Asha"
    assert params[3] == NOW and params[4] == NOW + timedelta(days=7)
    # subscribed to the trial Listmonk list + Day-1 email sent
    assert listmonk.added[0][2] == [TRIAL_LIST_ID]
    assert len(listmonk.sent) == 1


def test_trial_started_is_audited_insert_only():
    ob, _, audit, _ = _ob(user_row=_user_row())
    ob.onboard_new_user("asha@example.com", "Asha", now=NOW)
    assert len(audit.calls) == 1
    call = audit.calls[0]
    assert call["action"] == "trial_started"
    assert call["actor"] == "trial_onboarding"
    assert call["user_id"].startswith("trial_")


def test_duplicate_email_raises_and_creates_no_user():
    ob, pg, audit, listmonk = _ob(existing_email=("trial_existing",))
    try:
        ob.onboard_new_user("dupe@example.com", "Dupe", now=NOW)
        raised = False
    except ValueError:
        raised = True
    assert raised
    assert pg.inserted_users == []
    assert audit.calls == [] and listmonk.sent == []


# ── compute_signals_missed: B-CMP-3 no-leak ───────────────────────────────────


def test_compute_signals_missed_excludes_trial_visible_and_has_no_numbers():
    ob, _, _, _ = _ob()
    ob._todays_events = lambda now=None: [
        # trial-visible (OI_SPIKE, NIFTY, conf>=80) → EXCLUDED
        {"signal_type": "OI_SPIKE", "underlying_index": "NIFTY", "confidence": 88, "hour": 10},
        # paid-only type (not in TRIAL_SIGNAL_TYPES) → MISSED
        {"signal_type": "GEX_FLIP", "underlying_index": "NIFTY", "confidence": 72, "hour": 11},
        # trial type but conf < 80 → not trial-visible → MISSED
        {"signal_type": "OI_SPIKE", "underlying_index": "BANKNIFTY", "confidence": 65, "hour": 12},
        # below paid floor (conf < 60) → EXCLUDED entirely
        {"signal_type": "PCR_TREND", "underlying_index": "NIFTY", "confidence": 50, "hour": 13},
    ]
    missed = ob.compute_signals_missed("trial_x", now=NOW)

    types = {m["signal_type"] for m in missed}
    assert types == {"GEX_FLIP", "OI_SPIKE"}  # the two genuinely-missed rows
    assert len(missed) == 2
    # NO numeric market-data fields anywhere in the teaser dicts
    allowed_keys = {"signal_type", "symbol", "time", "teaser_description"}
    for m in missed:
        assert set(m) == allowed_keys
        assert all(not isinstance(v, (int, float)) for v in m.values())
        assert "confidence" not in m and "strike" not in m and "oi" not in m


# ── B-AI-1: Day-5 email passes the advice-filter and ships ─────────────────────


def test_day5_email_passes_advice_filter_and_sends():
    ob, _, _, listmonk = _ob(user_row=_user_row())
    ob._todays_events = lambda now=None: [
        {"signal_type": "GEX_FLIP", "underlying_index": "NIFTY", "confidence": 72, "hour": 11},
    ]
    sent = ob.send_onboarding_email("trial_x", 5, now=NOW)
    assert sent is True
    body = listmonk.sent[0][2]["body"]
    assert FILTER.is_safe(body)
    assert "Gex Flip activity on NIFTY" in body  # teaser present, no numbers
