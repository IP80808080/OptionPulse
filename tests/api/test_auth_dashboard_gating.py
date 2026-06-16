"""
FE1.2 — pure tier-gating / SSE-core tests (B-CMP-3 / B-DATA-1 / B-AI-1).

These exercise the load-bearing boundary logic in `services.api.readers` with NO web
dependency, so they actually RUN in CI: the file is named `test_auth*` (and lives in
the tier-gating/auth domain — `TierGuard`), so the `lint-auth` job's `-k auth` selector
picks it up and its `find tests/ -name "test_auth*"` guard fires. Async is driven via
`asyncio.run` (the auth CI image has pytest but no pytest-asyncio). The FastAPI route
wiring is covered separately in `test_dashboard_endpoints.py` / `test_stream.py`
(skipped in CI via `importorskip`).
"""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from services.api import readers
from services.api.auth.tier_guard import TierGuard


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


def _future():
    return datetime.now(timezone.utc) + timedelta(days=2)


def _paid_guard():
    return TierGuard(_FakeConn(user_row=("paid", None), sub_row=(1,)))


def _trial_guard():
    return TierGuard(_FakeConn(user_row=("trial", _future())))


@pytest.fixture(autouse=True)
def _founder_env(monkeypatch):
    monkeypatch.setenv("FOUNDER_USER_IDS", "1")


# ── gate_panel: numeric only for entitled tiers, never leaks (B-CMP-3) ──────────────


def test_gate_panel_paid_returns_numeric():
    guard = _paid_guard()
    out = readers.gate_panel(
        guard, "u-paid", panel="vix", symbol="INDIA_VIX",
        build_value=lambda: {"vix": 14.27},
    )
    assert out["status"] == "ok"
    assert out["vix"] == 14.27


def test_gate_panel_trial_is_locked_and_build_value_never_called():
    guard = _trial_guard()
    called = {"n": 0}

    def build():
        called["n"] += 1
        return {"vix": 14.27}

    out = readers.gate_panel(
        guard, "u-trial", panel="vix", symbol="INDIA_VIX", build_value=build
    )
    assert out["status"] == "locked"
    assert called["n"] == 0  # numeric never even computed → cannot leak
    assert "14.27" not in json.dumps(out)
    assert out["category"] == "India VIX"  # category + symbol label only


def test_gate_panel_paid_no_data_is_coming_soon():
    guard = _paid_guard()
    out = readers.gate_panel(
        guard, "u-paid", panel="gex", symbol="NIFTY", build_value=lambda: None
    )
    assert out["status"] == "coming_soon"


def test_gate_panel_negative_leak_across_all_panels():
    """A trial response for every panel carries NONE of the paid numeric values."""
    paid_numerics = {"14.27", "0.92", "123456789.0", "21500.0", "987654"}

    def build():
        return {
            "vix": 14.27, "pcr": 0.92, "gex_total": 123456789.0,
            "max_pain": 21500.0, "oi": 987654,
        }

    guard = _trial_guard()
    for panel in readers.PANEL_CATEGORY:
        out = readers.gate_panel(
            guard, "u-trial", panel=panel, symbol="NIFTY", build_value=build
        )
        blob = json.dumps(out)
        assert out["status"] == "locked"
        for num in paid_numerics:
            assert num not in blob


# ── event_visible_to: tier + ToS-cleared-source gating (B-CMP-3 / B-DATA-1) ─────────


def _evt(**kw):
    base = {
        "signal_type": "OI_SPIKE", "confidence": 95, "tier_min": 1,
        "underlying_index": "NIFTY", "source": "kite",
    }
    base.update(kw)
    return base


def test_event_visible_founder_sees_uncleared_source():
    guard = TierGuard(_FakeConn())  # user "1" is founder via env
    assert readers.event_visible_to(guard, "1", _evt(source="nse_hidden")) is True


def test_event_visible_paid_blocks_uncleared_source_b_data_1():
    guard = _paid_guard()
    # nse_hidden is Tier-0-only (ADR-0023) → must not reach a paid subscriber.
    assert readers.event_visible_to(guard, "u-paid", _evt(source="nse_hidden")) is False
    assert readers.event_visible_to(guard, "u-paid", _evt(source="kite")) is True


def test_event_visible_trial_expired_sees_nothing():
    past = datetime.now(timezone.utc) - timedelta(days=8)
    guard = TierGuard(_FakeConn(user_row=("trial", past)))
    assert readers.event_visible_to(guard, "u-exp", _evt(source="kite")) is False


# ── serialize_event drops internal fields (B-AI-1 descriptive-only) ─────────────────


def test_serialize_event_drops_source():
    out = readers.serialize_event(_evt(id="x1", source="kite", payload="OI added"))
    assert "source" not in out
    assert out["signal_type"] == "OI_SPIKE"
    assert out["payload"] == "OI added"


def test_format_sse_frame_shape():
    frame = readers.format_sse({"a": 1}, event_id="42")
    assert frame.startswith("id: 42\nevent: signal\ndata: ")
    assert frame.endswith("\n\n")


# ── stream_signal_events: per-event re-gate, TTL bound, anon/trial leak (B-CMP-3) ───


class _FakeConsumer:
    def __init__(self, messages):
        self._messages = messages
        self.started = self.stopped = False

    def __aiter__(self):
        async def gen():
            for m in self._messages:
                yield m

        return gen()


def _drain(agen):
    async def run():
        return [frame async for frame in agen]

    return asyncio.run(run())


def test_stream_paid_receives_cleared_events_only():
    guard = _paid_guard()
    msgs = [
        SimpleNamespace(value=_evt(id="a", source="kite", confidence=70)),
        SimpleNamespace(value=_evt(id="b", source="nse_hidden", confidence=95)),  # B-DATA-1 drop
        SimpleNamespace(value=_evt(id="c", source="kite", signal_type="YOUTUBE_SENTIMENT", tier_min=0)),  # not in paid allowlist
    ]
    frames = _drain(
        readers.stream_signal_events(guard, "u-paid", _FakeConsumer(msgs), ttl_s=None)
    )
    assert len(frames) == 1  # nse_hidden (B-DATA-1) + YOUTUBE_SENTIMENT both dropped
    assert "id: a" in frames[0]
    assert "YOUTUBE_SENTIMENT" not in frames[0]


def test_stream_trial_sees_no_paid_numeric_leak():
    guard = _trial_guard()
    # A high-confidence paid OI_SPIKE the trial tier is NOT entitled to (conf 70 < 80,
    # and OI_SPIKE qualifies for trial only at conf>=80 on a major). Use a clearly
    # paid-only event and assert its numeric never appears in the trial stream.
    msgs = [SimpleNamespace(value=_evt(id="p", source="kite", confidence=72, tier_min=1))]
    frames = _drain(
        readers.stream_signal_events(guard, "u-trial", _FakeConsumer(msgs), ttl_s=None)
    )
    assert frames == []  # trial not entitled → nothing emitted
    assert "72" not in "".join(frames)


def test_stream_ttl_bound_stops_and_signals_reconnect():
    guard = _paid_guard()
    ticks = iter([0.0, 100.0, 200.0])  # start, then first-event check exceeds ttl

    def clock():
        return next(ticks)

    msgs = [SimpleNamespace(value=_evt(id="a", source="kite", confidence=70))]
    frames = _drain(
        readers.stream_signal_events(
            guard, "u-paid", _FakeConsumer(msgs), ttl_s=50.0, clock=clock
        )
    )
    assert len(frames) == 1
    assert frames[0].startswith(": ttl-expired")


def test_stream_max_events_caps_output():
    guard = _paid_guard()
    msgs = [
        SimpleNamespace(value=_evt(id=str(i), source="kite", confidence=70))
        for i in range(5)
    ]
    frames = _drain(
        readers.stream_signal_events(
            guard, "u-paid", _FakeConsumer(msgs), ttl_s=None, max_events=2
        )
    )
    assert len(frames) == 2
