"""
Tests for KiteAdapter — mocked KiteTicker, Valkey, Redpanda.

Covers: on_ticks dedup (100ms window), RawEvent field mapping,
session refresh via atomic write, get_primary_provider failover
when Kite is marked unhealthy.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.fixture()
def tmp_token(tmp_path: Path) -> Path:
    token_file = tmp_path / "kite_token"
    token_file.write_text("test_access_token_123")
    return token_file


@pytest.fixture()
def adapter(tmp_token: Path):
    from services.ingestion.market_data.adapters.kite import KiteAdapter

    a = KiteAdapter(
        api_key="test_key",
        api_secret="test_secret",
        access_token_path=str(tmp_token),
    )
    a._producer = AsyncMock()
    a._producer.send = AsyncMock()
    return a


# ── on_ticks dedup ────────────────────────────────────────────────────────────


def test_on_ticks_skips_zero_price(adapter):
    tick = {"instrument_token": 12345, "last_price": 0, "timestamp": 1717660800000}
    adapter.on_ticks(None, [tick])
    assert adapter.tick_count == 0


def test_on_ticks_increments_tick_count(adapter):
    tick = {
        "instrument_token": 12345,
        "last_price": 500.0,
        "oi": 10000,
        "volume": 5000,
        "timestamp": 1717660800000,
        "tradingsymbol": "NIFTY24JAN22000CE",
    }
    adapter._valkey = None
    adapter.on_ticks(None, [tick])
    assert adapter.tick_count == 1


def test_on_ticks_dedup_blocks_same_bucket(adapter):
    mock_valkey = MagicMock()
    mock_valkey.set = MagicMock(side_effect=[True, False])
    adapter._valkey = mock_valkey

    tick = {
        "instrument_token": 99999,
        "last_price": 100.0,
        "oi": 0,
        "volume": 0,
        "timestamp": 1717660800000,
        "tradingsymbol": "TEST",
    }
    adapter.on_ticks(None, [tick, tick])
    assert adapter.tick_count == 1


def test_on_ticks_dedup_allows_different_bucket(adapter):
    mock_valkey = MagicMock()
    mock_valkey.set = MagicMock(return_value=True)
    adapter._valkey = mock_valkey

    tick_a = {
        "instrument_token": 11111,
        "last_price": 100.0,
        "oi": 0,
        "volume": 0,
        "timestamp": 1717660800000,
        "tradingsymbol": "TESTA",
    }
    tick_b = {
        "instrument_token": 11111,
        "last_price": 101.0,
        "oi": 0,
        "volume": 0,
        "timestamp": 1717660800200,
        "tradingsymbol": "TEСТА",
    }
    adapter.on_ticks(None, [tick_a, tick_b])
    assert adapter.tick_count == 2


# ── RawEvent field mapping ────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_on_ticks_publishes_correct_raw_event_fields(adapter):
    published: list[dict] = []

    async def capture_publish(event, key):
        published.append(event)

    adapter._publish = capture_publish
    adapter._valkey = None

    tick = {
        "instrument_token": 260105,
        "tradingsymbol": "NIFTY24JUN22000CE",
        "last_price": 350.75,
        "oi": 250000,
        "volume": 12000,
        "timestamp": 1717660800000,
    }
    adapter.on_ticks(None, [tick])
    # Give the coroutine scheduled via run_coroutine_threadsafe time to complete
    await asyncio.sleep(0.05)

    assert len(published) == 1
    event = published[0]
    assert event["source"] == "kite"
    assert event["instrument_token"] == 260105
    assert event["tradingsymbol"] == "NIFTY24JUN22000CE"
    assert event["last_price"] == 350.75
    assert event["oi"] == 250000
    assert event["volume"] == 12000


def test_on_ticks_skips_missing_token(adapter):
    adapter._valkey = None
    tick = {"last_price": 100.0, "timestamp": 1717660800000}
    adapter.on_ticks(None, [tick])
    assert adapter.tick_count == 0


# ── Session refresh ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_refresh_session_writes_new_token_atomically(tmp_token: Path):
    from services.ingestion.market_data.adapters.kite import KiteAdapter

    request_token_file = tmp_token.with_suffix(".request")
    request_token_file.write_text("request_token_xyz")

    adapter = KiteAdapter(
        api_key="key",
        api_secret="secret",
        access_token_path=str(tmp_token),
    )

    mock_kite = MagicMock()
    mock_kite.generate_session = MagicMock(
        return_value={"access_token": "new_token_abc"}
    )
    adapter._kite = mock_kite

    await adapter.refresh_session()

    assert tmp_token.read_text() == "new_token_abc"


@pytest.mark.asyncio
async def test_refresh_session_handles_missing_request_token(tmp_token: Path):
    from services.ingestion.market_data.adapters.kite import KiteAdapter

    adapter = KiteAdapter(
        api_key="key",
        api_secret="secret",
        access_token_path=str(tmp_token),
    )
    adapter._kite = MagicMock()
    await adapter.refresh_session()


# ── Instrument cache ──────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_instruments_returns_cached(tmp_token: Path):
    from services.ingestion.market_data.adapters.kite import KiteAdapter

    adapter = KiteAdapter("k", "s", access_token_path=str(tmp_token))
    cached = [{"instrument_token": 1, "tradingsymbol": "NIFTY24JAN22000CE", "exchange": "NFO", "expiry": "2024-01-25", "strike": 22000.0, "lot_size": 50, "segment": "NFO-OPT"}]
    mock_valkey = MagicMock()
    mock_valkey.get = MagicMock(return_value=json.dumps(cached))
    adapter._valkey = mock_valkey
    adapter._kite = MagicMock()

    result = await adapter.get_instruments()
    assert result == cached
    adapter._kite.instruments.assert_not_called()


# ── Failover via registry ─────────────────────────────────────────────────────


def test_registry_returns_upstox_when_kite_unhealthy():
    from services.ingestion.market_data.registry import MultiProviderRegistry

    with patch("services.ingestion.market_data.registry._health_gauge", None):
        with patch("services.ingestion.market_data.registry._errors_counter", None):
            r = MultiProviderRegistry()

    kite_adapter = MagicMock()
    kite_adapter.name = "kite"
    kite_adapter.tick_count = 0
    upstox_adapter = MagicMock()
    upstox_adapter.name = "upstox"
    upstox_adapter.tick_count = 0

    r.register("kite", kite_adapter)
    r.register("upstox", upstox_adapter)

    with patch("services.ingestion.market_data.registry.asyncio"):
        r.mark_unhealthy("kite")

    assert r.get_primary_provider() is upstox_adapter
