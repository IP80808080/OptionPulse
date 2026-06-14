"""
Router tests for P3.5 — /api/v1/signals (services/api/routers/signals.py).

fastapi is absent from the auth CI image, so the module is guarded by
pytest.importorskip("fastapi"): runs locally, skips in CI. The TierGuard decision
logic itself is covered dependency-free in test_tier_guard.py.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from services.api.auth.tier_guard import TierGuard  # noqa: E402
from services.api.routers.signals import create_signals_router  # noqa: E402


class _FakeCursor:
    def __init__(self, user_row, sub_row):
        self._user_row, self._sub_row, self._last = user_row, sub_row, None

    def execute(self, sql, params=None):
        self._last = self._user_row if "FROM users" in sql else (
            self._sub_row if "FROM subscriptions" in sql else None
        )

    def fetchone(self):
        return self._last


class _FakeConn:
    def __init__(self, user_row=None, sub_row=None):
        self._cur = _FakeCursor(user_row, sub_row)

    def cursor(self):
        return self._cur


def _future():
    return datetime.now(timezone.utc) + timedelta(days=2)


def _client(guard, user_id, query_live=None, query_eod=None):
    def fake_user():
        return SimpleNamespace(user_id=user_id)

    app = FastAPI()
    app.include_router(
        create_signals_router(
            guard,
            fake_user,
            query_live or (lambda limit, tier: []),
            query_eod or (lambda symbols, top_n: []),
        )
    )
    return TestClient(app)


@pytest.fixture(autouse=True)
def _founder_env(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")


def test_live_returns_403_for_trial_user():
    guard = TierGuard(_FakeConn(user_row=("trial", _future())))
    resp = _client(guard, "u-trial").get("/api/v1/signals/live")
    assert resp.status_code == 403


def test_live_filters_signals_by_per_signal_gate_for_paid_user():
    guard = TierGuard(_FakeConn(user_row=("paid", None), sub_row=(1,)))
    live = [
        {"signal_type": "OI_SPIKE", "confidence": 70, "tier_min": 1, "underlying_index": "NIFTY"},
        {"signal_type": "YOUTUBE_SENTIMENT", "confidence": 95, "tier_min": 0, "underlying_index": "NIFTY"},
    ]
    resp = _client(guard, "u-paid", query_live=lambda limit, tier: live).get(
        "/api/v1/signals/live"
    )
    assert resp.status_code == 200
    out = resp.json()["signals"]
    assert [s["signal_type"] for s in out] == ["OI_SPIKE"]  # YOUTUBE_SENTIMENT filtered


def test_eod_returns_only_index_majors_for_trial_user():
    guard = TierGuard(_FakeConn(user_row=("trial", _future())))
    captured = {}

    def query_eod(symbols, top_n):
        captured["symbols"] = symbols
        return [{"symbol": s, "signal_type": "OI_SPIKE"} for s in symbols]

    resp = _client(guard, "u-trial", query_eod=query_eod).get("/api/v1/signals/eod")
    assert resp.status_code == 200
    assert captured["symbols"] == ["NIFTY", "BANKNIFTY"]
    assert {s["symbol"] for s in resp.json()["signals"]} == {"NIFTY", "BANKNIFTY"}


def test_eod_returns_403_for_expired_trial_user():
    past = datetime.now(timezone.utc) - timedelta(days=8)
    guard = TierGuard(_FakeConn(user_row=("trial", past)))
    resp = _client(guard, "u-expired").get("/api/v1/signals/eod")
    assert resp.status_code == 403
