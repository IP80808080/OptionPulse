"""Tests for TrialDigestEmailer — hard gate (schema-safe + append-only audit),
upgrade CTA, advice-filter, and run_daily routing."""

from datetime import datetime, timedelta
from unittest.mock import MagicMock

from services.delivery.email.trial_digest import TrialDigestEmailer


class FakeCursor:
    def __init__(self, rows):
        self._rows = rows
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))

    def fetchall(self):
        return self._rows


class FakePg:
    def __init__(self, rows=None):
        self._cur = FakeCursor(rows or [])
        self.committed = False

    def cursor(self):
        return self._cur

    def commit(self):
        self.committed = True


def _emailer(rows=None, ch=None, listmonk=None):
    lm = listmonk or MagicMock()
    lm.send_transactional.return_value = True
    return TrialDigestEmailer(lm, FakePg(rows or []), ch)


def _user(days_ago: int, uid=1):
    return {"id": uid, "email": f"u{uid}@x.com", "trial_started_at": datetime.now() - timedelta(days=days_ago)}


def test_apply_hard_gate_expires_without_invalid_enum_and_appends_audit():
    em = _emailer()
    em.apply_hard_gate(_user(8))

    sql_all = " ".join(s for s, _ in em._pg.cursor().executed)
    # schema-safe: expire via trial_expires_at, never the invalid 'trial_expired' tier
    assert "UPDATE users SET trial_expires_at = NOW()" in sql_all
    assert "trial_expired'" not in sql_all  # not assigned as a tier value
    # B-CMP-2: append-only audit — INSERT only, no UPDATE/DELETE on audit_log
    assert "INSERT INTO audit_log" in sql_all
    assert "UPDATE audit_log" not in sql_all and "DELETE" not in sql_all
    assert em._pg.committed is True
    em._listmonk.send_transactional.assert_called_once()


def test_trial_digest_body_has_upgrade_cta():
    em = _emailer()
    signals = [{"signal_type": "OI_SPIKE", "symbol": "NIFTY", "confidence": 72}]
    ok = em.send_trial_digest(_user(2), signals, total_today=5)

    assert ok is True
    body = em._listmonk.send_transactional.call_args[0][2]["body"]
    assert "only visible to paid subscribers" in body
    assert "Upgrade" in body
    assert "more alerts were detected today" in body


def test_trial_digest_body_passes_advice_filter():
    from services.enrichment.advice_filter import FILTER

    em = _emailer()
    em.send_trial_digest(_user(1), [{"signal_type": "PCR_EXTREME", "symbol": "BANKNIFTY", "confidence": 80}], 4)
    body = em._listmonk.send_transactional.call_args[0][2]["body"]
    assert FILTER.is_safe(body) is True


def test_run_daily_gates_expired_and_sends_active():
    # one 8-day (expired) + one 3-day (active) trial user
    rows = [
        (1, "old@x.com", datetime.now() - timedelta(days=8)),
        (2, "new@x.com", datetime.now() - timedelta(days=3)),
    ]
    em = _emailer(rows=rows, ch=None)
    em.run_daily()

    # expired user -> hard gate committed an audit row; both users got an email
    assert em._pg.committed is True
    audit_inserts = [s for s, _ in em._pg.cursor().executed if "INSERT INTO audit_log" in s]
    assert len(audit_inserts) == 1
    assert em._listmonk.send_transactional.call_count == 2
