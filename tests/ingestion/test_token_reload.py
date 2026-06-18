"""token reload — file watcher, reauth encode/decode/dispatch, tick liveness."""

from __future__ import annotations

import asyncio

import pytest

from services.ingestion.market_data import reload as rl


@pytest.mark.asyncio
async def test_watch_token_file_fires_on_change(tmp_path):
    p = tmp_path / "kite_token"
    p.write_text("first")
    fired = []

    async def on_change():
        fired.append(True)

    async def rewrite_after_a_tick():
        await asyncio.sleep(0.02)
        p.write_text("second-different-value")

    await asyncio.gather(
        rl.watch_token_file(p, on_change, interval=0.01, max_iterations=6),
        rewrite_after_a_tick(),
    )
    assert fired, "watcher should fire when token content changes"


@pytest.mark.asyncio
async def test_watch_token_file_quiet_when_unchanged(tmp_path):
    p = tmp_path / "kite_token"
    p.write_text("stable")
    fired = []

    async def on_change():
        fired.append(True)

    await rl.watch_token_file(p, on_change, interval=0.01, max_iterations=4)
    assert not fired


def test_encode_decode_reauth_roundtrip():
    assert rl.decode_reauth(rl.encode_reauth("angel")) == "angel"


def test_decode_reauth_rejects_garbage():
    assert rl.decode_reauth(b"not json") is None
    assert rl.decode_reauth(None) is None
    assert rl.decode_reauth(b'{"action":"other","broker":"angel"}') is None
    assert rl.decode_reauth(b'{"action":"reauth"}') is None


@pytest.mark.asyncio
async def test_dispatch_reauth_routes_to_handler():
    called = []

    async def angel_handler():
        called.append("angel")

    handled = await rl.dispatch_reauth(rl.encode_reauth("angel"), {"angel": angel_handler})
    assert handled and called == ["angel"]

    # Unmatched broker is ignored.
    handled = await rl.dispatch_reauth(rl.encode_reauth("shoonya"), {"angel": angel_handler})
    assert handled is False


def test_tick_liveness():
    live = rl.TickLiveness(stale_after_seconds=100)
    assert live.is_stale(now=1000) is False  # never ticked → not stale
    live.mark_tick(now=1000)
    assert live.seconds_since_tick(now=1050) == 50
    assert live.is_stale(now=1050) is False
    assert live.is_stale(now=1200) is True


@pytest.mark.asyncio
async def test_consume_reauth_noop_without_aiokafka(monkeypatch):
    # Force the aiokafka import to fail → consumer returns cleanly (no hang).
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *a, **k):
        if name == "aiokafka":
            raise ImportError("simulated")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    async def on_reauth():
        pass

    await asyncio.wait_for(
        rl.consume_reauth("angel", on_reauth, brokers_servers="localhost:9092"),
        timeout=1.0,
    )
