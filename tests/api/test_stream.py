"""
FE1.2 — SSE stream route test (fastapi).

`fastapi` is absent from the CI images, so this module is skipped there via the
module-level `pytest.importorskip` (runs locally / in a venv with FastAPI). The gating
+ TTL + per-event re-check core is covered dependency-free in
`test_auth_dashboard_gating.py`; here we assert the route emits `text/event-stream`,
mounts the injected consumer, and gates frames end-to-end through `TierGuard`.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from services.api.auth.tier_guard import TierGuard  # noqa: E402
from services.api.routers.stream import create_stream_router  # noqa: E402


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


class _FakeConsumer:
    def __init__(self, messages):
        self._messages = messages
        self.started = self.stopped = False

    async def start(self):
        self.started = True

    async def stop(self):
        self.stopped = True

    def __aiter__(self):
        async def gen():
            for m in self._messages:
                yield m

        return gen()


def _evt(**kw):
    base = {
        "signal_type": "OI_SPIKE", "confidence": 70, "tier_min": 1,
        "underlying_index": "NIFTY", "source": "kite",
    }
    base.update(kw)
    return base


def _client(guard, user_id, consumer):
    def fake_user():
        return SimpleNamespace(user_id=user_id)

    app = FastAPI()
    app.include_router(
        create_stream_router(
            guard, fake_user, consumer_factory=lambda: consumer, ttl_s=None
        )
    )
    return TestClient(app)


@pytest.fixture(autouse=True)
def _founder_env(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")


def test_stream_emits_event_stream_for_paid():
    guard = TierGuard(_FakeConn(user_row=("paid", None), sub_row=(1,)))
    consumer = _FakeConsumer(
        [
            SimpleNamespace(value=_evt(id="a")),
            SimpleNamespace(value=_evt(id="b", source="nse_hidden")),  # B-DATA-1 drop
        ]
    )
    resp = _client(guard, "u-paid", consumer).get("/api/v1/signals/stream")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")
    assert "id: a" in resp.text
    assert "id: b" not in resp.text  # uncleared source never streamed to paid
    assert consumer.started and consumer.stopped


def test_stream_emits_nothing_for_trial_paid_only_event():
    guard = TierGuard(
        _FakeConn(user_row=("trial", None))
    )  # trial with no expiry → active trial
    consumer = _FakeConsumer([SimpleNamespace(value=_evt(id="a", confidence=72))])
    resp = _client(guard, "u-trial", consumer).get("/api/v1/signals/stream")
    assert resp.status_code == 200
    assert "id: a" not in resp.text  # trial not entitled to this paid event
