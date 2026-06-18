"""breaker — credential errors open immediately; transient errors back off then open."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from services.jugaad.breaker import CircuitBreaker

UTC = timezone.utc


def test_credential_error_opens_immediately(sandbox):
    cb = CircuitBreaker()
    rec = cb.record_failure("angel", credential_error=True, error="invalid_totp")
    assert rec.open is True
    assert cb.allow("angel") is False
    assert cb.is_open("angel") is True


def test_transient_backoff_then_open(sandbox):
    cb = CircuitBreaker()
    now = datetime(2026, 6, 17, 6, 0, tzinfo=UTC)
    r1 = cb.record_failure("upstox", credential_error=False, error="network", now=now)
    assert r1.open is False
    assert cb.allow("upstox", now=now) is False  # backing off
    assert cb.allow("upstox", now=now + timedelta(minutes=1)) is True  # 30s elapsed

    cb.record_failure("upstox", credential_error=False, error="network", now=now)
    r3 = cb.record_failure("upstox", credential_error=False, error="network", now=now)
    assert r3.open is True  # 3rd transient → open


def test_success_resets(sandbox):
    cb = CircuitBreaker()
    cb.record_failure("upstox", credential_error=False, error="x")
    cb.record_success("upstox")
    assert cb.is_open("upstox") is False
    assert cb.allow("upstox") is True


def test_state_persists_across_instances(sandbox):
    cb1 = CircuitBreaker()
    cb1.record_failure("angel", credential_error=True, error="bad")
    # A fresh breaker (crash-loop restart) must still see the open state.
    cb2 = CircuitBreaker()
    assert cb2.is_open("angel") is True


def test_manual_reset(sandbox):
    cb = CircuitBreaker()
    cb.record_failure("angel", credential_error=True, error="bad")
    cb.reset("angel")
    assert cb.is_open("angel") is False
