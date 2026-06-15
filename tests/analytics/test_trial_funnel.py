"""
Tests for TrialFunnelAnalytics (TRIAL.3).

Coverage (no live ClickHouse — a fake records inserts and returns canned query rows):
  • record_event inserts exactly one positional row with the correct event_type/trial_day.
  • daily_funnel_report computes conversion_rate = 20.0 for 5 signups + 1 upgrade, and
    0.0 (no ZeroDivision) when there are no signups.
  • email_open_rates_by_day returns a dict keyed {1, 5, 7} with sent/opened/clicked.
  • the rendered report passes the advice-filter and never uses the word "signal" (B-AI-1).
  • the 003 migration types user_id as String (not UInt64), is MergeTree with a 365-day
    TTL, and the down-migration drops the table (B-OPS-1 rollback).
  • schedule_daily registers a 19:00 IST cron job.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from services.analytics.trial_funnel import FUNNEL_EMAIL_DAYS, TrialFunnelAnalytics
from services.enrichment.advice_filter import FILTER

NOW = datetime(2026, 6, 16, 9, 0, tzinfo=timezone.utc)
_MIGRATIONS = Path(__file__).resolve().parents[2] / "db" / "clickhouse" / "migrations"


class _Res:
    def __init__(self, rows):
        self.result_rows = rows


class _Ch:
    def __init__(self, funnel_row=None, open_rows=None):
        self.inserted = []
        self._funnel_row = funnel_row
        self._open_rows = open_rows or {}

    def insert(self, table, data):
        self.inserted.append((table, data))

    def query(self, sql, parameters=None):
        if "countDistinctIf" in sql:
            return _Res([self._funnel_row] if self._funnel_row is not None else [])
        if "trial_day" in sql:
            day = (parameters or {}).get("day")
            return _Res([self._open_rows.get(day, (0, 0, 0))])
        return _Res([])


# ── record_event ──────────────────────────────────────────────────────────────


def test_record_event_inserts_one_positional_row():
    ch = _Ch()
    a = TrialFunnelAnalytics(ch)
    a.record_event("trial_abc", "signup", trial_day=1, metadata={"src": "web"}, ts=NOW)

    assert len(ch.inserted) == 1
    table, data = ch.inserted[0]
    assert table == "flow.trial_events"
    row = data[0]
    assert row[0] == "trial_abc"      # user_id String
    assert row[1] == "signup"         # event_type
    assert row[2] == 1                # trial_day int
    assert '"src": "web"' in row[3]   # metadata JSON
    assert row[4] == NOW              # ts supplied (no DEFAULT reliance)


def test_record_event_noop_without_ch():
    TrialFunnelAnalytics(None).record_event("trial_abc", "signup")  # must not raise


# ── daily_funnel_report ─────────────────────────────────────────────────────────


def test_daily_funnel_report_conversion_rate_20pct():
    a = TrialFunnelAnalytics(_Ch(funnel_row=(5, 3, 4, 1)))
    rep = a.daily_funnel_report()
    assert rep["signups"] == 5
    assert rep["upgraded"] == 1
    assert rep["conversion_rate"] == 20.0
    assert rep["lookback_days"] == 30


def test_daily_funnel_report_zero_signups_no_zerodivision():
    a = TrialFunnelAnalytics(_Ch(funnel_row=(0, 0, 0, 0)))
    assert a.daily_funnel_report()["conversion_rate"] == 0.0


# ── email_open_rates_by_day ─────────────────────────────────────────────────────


def test_email_open_rates_returns_days_1_5_7():
    ch = _Ch(open_rows={1: (10, 6, 2), 5: (8, 4, 1), 7: (7, 3, 3)})
    rates = TrialFunnelAnalytics(ch).email_open_rates_by_day()
    assert set(rates) == set(FUNNEL_EMAIL_DAYS) == {1, 5, 7}
    assert rates[1] == {"sent": 10, "opened": 6, "clicked": 2}
    assert rates[7]["clicked"] == 3


def test_email_open_rates_zeros_without_ch():
    rates = TrialFunnelAnalytics(None).email_open_rates_by_day()
    assert set(rates) == {1, 5, 7}
    assert all(v == {"sent": 0, "opened": 0, "clicked": 0} for v in rates.values())


# ── report rendering / delivery: B-AI-1 ─────────────────────────────────────────


def test_format_report_is_advice_safe_and_has_no_signal_word():
    a = TrialFunnelAnalytics(_Ch(funnel_row=(5, 3, 4, 1), open_rows={1: (10, 6, 2)}))
    text = a.format_report()
    assert FILTER.is_safe(text)
    assert "signal" not in text.lower()
    assert "Conversion rate: 20.0%" in text


def test_send_daily_report_sends_safe_body():
    sent = []

    class _Tg:
        def send_message(self, text):
            sent.append(text)

    a = TrialFunnelAnalytics(_Ch(funnel_row=(5, 3, 4, 1)))
    assert a.send_daily_report(_Tg()) is True
    assert sent and FILTER.is_safe(sent[0])


def test_send_daily_report_no_telegram_returns_false():
    a = TrialFunnelAnalytics(_Ch(funnel_row=(1, 0, 0, 0)))
    assert a.send_daily_report(None) is False


# ── migration: schema-correct (B-OPS-1 rollback) ────────────────────────────────


def test_migration_types_user_id_string_mergetree_ttl365():
    up = (_MIGRATIONS / "003_trial_events.sql").read_text()
    assert "flow.trial_events" in up
    assert "user_id     String" in up           # String, matching TEXT PK
    assert "user_id     UInt64" not in up        # NOT the spec's UInt64 column type
    assert "ENGINE = MergeTree()" in up
    assert "TTL ts + INTERVAL 365 DAY" in up


def test_down_migration_drops_table():
    down = (_MIGRATIONS / "003_trial_events_down.sql").read_text()
    assert "DROP TABLE IF EXISTS flow.trial_events" in down


# ── scheduling ──────────────────────────────────────────────────────────────────


def test_schedule_daily_registers_1900_ist_cron():
    pytest.importorskip("apscheduler")
    from apscheduler.schedulers.asyncio import AsyncIOScheduler

    a = TrialFunnelAnalytics(_Ch())
    sched = a.schedule_daily(AsyncIOScheduler(), telegram=object())
    jobs = sched.get_jobs()
    assert len(jobs) == 1
    trig = str(jobs[0].trigger)
    assert "hour='19'" in trig and "minute='0'" in trig
