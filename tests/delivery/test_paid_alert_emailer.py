"""Tests for PaidAlertEmailer — allowlist, confidence floor, source clearance,
tier-gated query, daily cap, advice-filter suppression."""

from unittest.mock import MagicMock

from services.delivery.email.paid_alert_emailer import (
    MAX_EMAILS_PER_DAY_PER_SUBSCRIBER,
    PaidAlertEmailer,
)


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


class FakeValkey:
    def __init__(self):
        self.kv = {}

    def get(self, k):
        return self.kv.get(k)

    def incr(self, k):
        self.kv[k] = int(self.kv.get(k, 0)) + 1
        return self.kv[k]

    def expire(self, k, ttl):
        pass


def _event(signal_type="OI_SPIKE", confidence=75.0, source="kite", **kw):
    ev = {
        "signal_type": signal_type,
        "symbol": "NIFTY",
        "strike": 22000.0,
        "option_type": "CE",
        "confidence": confidence,
        "source": source,
        "narrative": "OI rose by 5,00,000 lots at the 22000 CE strike.",
        "oi_change": 500000,
        "pcr": 0.85,
        "india_vix": 18.0,
    }
    ev.update(kw)
    return ev


_ONE_PAID_SUB = [(1, "paid@example.com", [], [], 60)]


def _emailer(rows=None, valkey=None, listmonk=None):
    lm = listmonk or MagicMock()
    lm.send_transactional.return_value = True
    return PaidAlertEmailer(lm, FakePg(rows if rows is not None else _ONE_PAID_SUB), valkey)


def test_skips_disallowed_signal_type():
    em = _emailer()
    em.process_enriched_event(_event(signal_type="YOUTUBE_SENTIMENT"))
    em._listmonk.send_transactional.assert_not_called()


def test_skips_low_confidence():
    em = _emailer()
    em.process_enriched_event(_event(confidence=55.0))
    em._listmonk.send_transactional.assert_not_called()


def test_skips_uncleared_source():
    # nse_hidden is gated by PRB-002 — must not reach paid subscribers (B-DATA-1).
    em = _emailer()
    em.process_enriched_event(_event(source="nse_hidden"))
    em._listmonk.send_transactional.assert_not_called()


def test_skips_missing_source_default_deny():
    em = _emailer()
    em.process_enriched_event(_event(source=""))
    em._listmonk.send_transactional.assert_not_called()


def test_sends_for_cleared_kite_source():
    em = _emailer(valkey=FakeValkey())
    em.process_enriched_event(_event(source="kite"))
    em._listmonk.send_transactional.assert_called_once()
    assert em._listmonk.send_transactional.call_args[0][0] == "paid@example.com"


def test_paid_query_is_tier_gated():
    em = _emailer()
    em.process_enriched_event(_event())
    sql = em._pg.cursor().executed[0][0]
    assert "u.tier = 'paid'" in sql
    assert "s.status = 'active'" in sql


def test_daily_cap_blocks_21st_email():
    valkey = FakeValkey()
    valkey.kv[f"email:daily:1:{__import__('datetime').date.today().isoformat()}"] = (
        MAX_EMAILS_PER_DAY_PER_SUBSCRIBER
    )
    em = _emailer(valkey=valkey)
    em.process_enriched_event(_event())
    em._listmonk.send_transactional.assert_not_called()


def test_advice_filter_suppresses_directive_narrative():
    em = _emailer(valkey=FakeValkey())
    # A directive narrative ("bullish") must never ship (B-AI-1).
    sent = em.send_paid_alert(
        {"id": 1, "email": "paid@example.com"},
        _event(narrative="NIFTY looks bullish, buy the dip"),
    )
    assert sent is False
    em._listmonk.send_transactional.assert_not_called()
