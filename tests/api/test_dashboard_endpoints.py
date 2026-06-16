"""
FE1.2 — dashboard read-endpoint route tests (fastapi).

`fastapi` is absent from the CI images, so this module is skipped there via the
module-level `pytest.importorskip` (runs locally / in a venv with FastAPI). The pure
gating logic is covered dependency-free in `test_auth_dashboard_gating.py`. Here we
assert the wiring end-to-end: a paid session sees the numeric panel, a trial session
sees a locked teaser with NO restricted numeric (B-CMP-3 negative-leak), and a panel
with no backing data returns a `coming_soon` shell.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from services.api.auth.tier_guard import TierGuard  # noqa: E402
from services.api.routers.dashboard import create_dashboard_router  # noqa: E402


class _FakeCursor:
    def __init__(self, user_row, sub_row):
        self._user_row, self._sub_row, self._last = user_row, sub_row, None

    def execute(self, sql, params=None):
        self._last = (
            self._user_row
            if "FROM users" in sql
            else (self._sub_row if "FROM subscriptions" in sql else None)
        )

    def fetchone(self):
        return self._last


class _FakeConn:
    def __init__(self, user_row=None, sub_row=None):
        self._cur = _FakeCursor(user_row, sub_row)

    def cursor(self):
        return self._cur


class _FakeValkey:
    def __init__(self, data):
        self._data = data

    def get(self, key):
        return self._data.get(key)


def _future():
    return datetime.now(timezone.utc) + timedelta(days=2)


def _client(guard, user_id, valkey=None, ch_client=None):
    def fake_user():
        return SimpleNamespace(user_id=user_id)

    app = FastAPI()
    app.include_router(
        create_dashboard_router(
            guard, fake_user, valkey=valkey, ch_client=ch_client
        )
    )
    return TestClient(app)


@pytest.fixture(autouse=True)
def _founder_env(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")


def test_paid_user_gets_numeric_vix():
    guard = TierGuard(_FakeConn(user_row=("paid", None), sub_row=(1,)))
    valkey = _FakeValkey({"live:vix": "14.27"})
    resp = _client(guard, "u-paid", valkey=valkey).get("/api/v1/dashboard/vix")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["vix"] == 14.27


def test_trial_user_gets_locked_vix_no_numeric_leak():
    guard = TierGuard(_FakeConn(user_row=("trial", _future())))
    valkey = _FakeValkey({"live:vix": "14.27"})
    resp = _client(guard, "u-trial", valkey=valkey).get("/api/v1/dashboard/vix")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "locked"
    assert body["category"] == "India VIX"
    assert "14.27" not in resp.text  # B-CMP-3: numeric never serialized for trial


def test_paid_user_gex_no_data_is_coming_soon():
    guard = TierGuard(_FakeConn(user_row=("paid", None), sub_row=(1,)))
    valkey = _FakeValkey({})  # no gex key present
    resp = _client(guard, "u-paid", valkey=valkey).get("/api/v1/dashboard/gex/NIFTY")
    assert resp.status_code == 200
    assert resp.json()["status"] == "coming_soon"


def test_gex_falls_back_to_prev_key():
    guard = TierGuard(_FakeConn(user_row=("paid", None), sub_row=(1,)))
    valkey = _FakeValkey({"gex:prev:NIFTY": "-450000.5"})
    resp = _client(guard, "u-paid", valkey=valkey).get("/api/v1/dashboard/gex/NIFTY")
    assert resp.json()["gex_total"] == -450000.5
