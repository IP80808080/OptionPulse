"""
Tests for ConversionEngine (TRIAL.2) — covers the boundary-guardian conditions.

No fastapi here, so this module imports cleanly and runs in the `-k` CI jobs.
Coverage:
  • generate_upgrade_url carries user_id + utm_source + plan.
  • apply_hard_gate expires the trial via trial_expires_at (schema-safe, NOT
    tier='trial_expired') and audits 'trial_expired' INSERT-only (B-CMP-2); the sent
    body passes the advice-filter (B-AI-1).
  • craft_what_you_missed returns a count + category/symbol teaser with NO numeric
    market data beyond the count (B-CMP-3 no-leak).
  • render_upgrade_cta passes the advice-filter, uses no "signal" word, embeds the
    upgrade URL (B-AI-1).
  • the resulting expired trial derives 'trial_expired' at the TierGuard access layer
    → a paid-gated route would 403 (B-CMP-3 access-layer enforcement).
"""
from __future__ import annotations

from datetime import datetime, timezone

from services.api.auth.tier_guard import TierGuard
from services.enrichment.advice_filter import FILTER
from services.onboarding.conversion import UPGRADE_URL_BASE, ConversionEngine

NOW = datetime(2026, 6, 16, 9, 0, tzinfo=timezone.utc)


class _Cur:
    def __init__(self, db) -> None:
        self._db = db
        self._fetch = None

    def execute(self, sql, params=None):
        self._db.executed.append((" ".join(sql.split()), params))
        self._fetch = self._db.fetch

    def fetchone(self):
        return self._fetch


class _Pg:
    def __init__(self, fetch=None) -> None:
        self.fetch = fetch
        self.executed = []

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
        self.sent = []

    def send_transactional(self, email, template_id, data):
        self.sent.append((email, template_id, data))
        return True


def _engine(events=None):
    pg, audit, listmonk = _Pg(), _Audit(), _Listmonk()
    ce = ConversionEngine(listmonk, pg, audit)
    # Stub the ClickHouse-backed today's-events feed the FOMO teaser reads.
    ce._fomo._todays_events = lambda now=None: (events or [])
    return ce, pg, audit, listmonk


_MISSED = [
    # paid-only type → genuinely missed by a trial user
    {"signal_type": "GEX_FLIP", "underlying_index": "NIFTY", "confidence": 72, "hour": 11},
    # trial type but conf < 80 → not trial-visible → missed
    {"signal_type": "OI_SPIKE", "underlying_index": "BANKNIFTY", "confidence": 65, "hour": 12},
]


# ── generate_upgrade_url ──────────────────────────────────────────────────────


def test_generate_upgrade_url_has_utm_source_and_plan():
    ce, *_ = _engine()
    url = ce.generate_upgrade_url("trial_abc", "trial_expired", "annual")
    assert url.startswith(UPGRADE_URL_BASE + "?")
    assert "utm_source=trial_expired" in url
    assert "plan=annual" in url
    assert "user_id=trial_abc" in url


def test_generate_upgrade_url_defaults_to_monthly():
    ce, *_ = _engine()
    assert "plan=monthly" in ce.generate_upgrade_url("trial_abc", "day7")


# ── apply_hard_gate ───────────────────────────────────────────────────────────


def test_apply_hard_gate_expires_by_timestamp_not_tier():
    ce, pg, audit, listmonk = _engine(events=_MISSED)
    sent = ce.apply_hard_gate({"user_id": "trial_x", "email": "a@b.com", "username": "Asha"}, now=NOW)

    assert sent is True
    # schema-safe expiry: UPDATE sets trial_expires_at, never tier='trial_expired'
    update_sql, update_params = pg.executed[0]
    assert "UPDATE users SET trial_expires_at" in update_sql
    assert "tier" not in update_sql
    assert update_params == (NOW, "trial_x")


def test_apply_hard_gate_audits_trial_expired_insert_only():
    ce, _, audit, _ = _engine(events=_MISSED)
    ce.apply_hard_gate({"user_id": "trial_x", "email": "a@b.com", "username": "Asha"}, now=NOW)
    assert len(audit.calls) == 1
    call = audit.calls[0]
    assert call["action"] == "trial_expired"
    assert call["actor"] == "conversion_engine"
    assert call["user_id"] == "trial_x"


def test_apply_hard_gate_email_body_is_advice_safe():
    ce, _, _, listmonk = _engine(events=_MISSED)
    ce.apply_hard_gate({"user_id": "trial_x", "email": "a@b.com", "username": "Asha"}, now=NOW)
    body = listmonk.sent[0][2]["body"]
    assert FILTER.is_safe(body)
    # both upgrade links present, descriptive disclaimer present, no "signal" word
    assert "utm_source=trial_expired&plan=monthly" in body
    assert "plan=annual" in body
    assert "signal" not in body.lower()


# ── craft_what_you_missed: B-CMP-3 no-leak ────────────────────────────────────


def test_craft_what_you_missed_counts_and_has_no_numerics():
    ce, *_ = _engine(events=_MISSED)
    missed = ce.craft_what_you_missed("trial_x", now=NOW)
    assert missed["missed_count"] == 2
    assert missed["best_signal_type"] == "GEX_FLIP"
    assert missed["best_signal_symbol"] == "NIFTY"
    # teaser is category + symbol only — no confidence / OI / strike numbers
    assert "Gex Flip activity on NIFTY" == missed["teaser"]
    assert not any(ch.isdigit() for ch in missed["teaser"])


def test_craft_what_you_missed_empty_returns_neutral_teaser():
    ce, *_ = _engine(events=[])
    missed = ce.craft_what_you_missed("trial_x", now=NOW)
    assert missed["missed_count"] == 0
    assert FILTER.is_safe(missed["teaser"])


# ── render_upgrade_cta: B-AI-1 ────────────────────────────────────────────────


def test_render_upgrade_cta_is_advice_safe_and_embeds_url():
    ce, *_ = _engine(events=_MISSED)
    cta = ce.render_upgrade_cta("trial_x", "day5", now=NOW)
    assert cta  # not suppressed
    assert FILTER.is_safe(cta)
    assert "signal" not in cta.lower()
    assert "utm_source=day5" in cta
    assert "2 more alerts" in cta  # missed_count is the only numeric, and it's a count


# ── access-layer enforcement: expired trial → trial_expired at TierGuard ───────


def test_expired_trial_derives_trial_expired_and_fails_paid_gate():
    """After apply_hard_gate, the user's trial_expires_at is in the past, so TierGuard
    derives 'trial_expired' and a paid-gated route would 403 (B-CMP-3)."""
    past = datetime(2020, 1, 1, tzinfo=timezone.utc)  # unambiguously past (no wall-clock dep)
    guard = TierGuard(_Pg(fetch=("trial", past)))
    tier = guard.get_user_tier("trial_x")
    assert tier == "trial_expired"
    assert guard.meets_tier(tier, "paid") is False
    assert guard.meets_tier(tier, "trial") is False
