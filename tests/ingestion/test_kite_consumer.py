"""
Tests for KiteConsumerService — mocked KiteTicker, Valkey, Redpanda, registry.

Covers: on_ticks dedup (100ms window), partition_instruments index placement,
failover_watchdog silent-disconnect activation, activate_upstox_failover side
effects (registry.mark_unhealthy + founder alert via registry), and Redpanda
publish with instrument_token bytes as the message key.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.fixture()
def consumer():
    from services.ingestion.kite_consumer import KiteConsumerService

    kite = MagicMock()
    upstox = MagicMock()
    upstox.connect = AsyncMock()
    registry = MagicMock()

    svc = KiteConsumerService(kite, upstox, registry)
    svc._valkey = None
    svc._producer = AsyncMock()
    svc._producer.send = AsyncMock()
    return svc


# ── partition_instruments ─────────────────────────────────────────────────────


def test_partition_places_all_indices_in_connection_0(consumer):
    instruments = [
        {"instrument_token": 1, "tradingsymbol": "NIFTY"},
        {"instrument_token": 2, "tradingsymbol": "BANKNIFTY"},
        {"instrument_token": 3, "tradingsymbol": "FINNIFTY"},
        {"instrument_token": 4, "tradingsymbol": "MIDCPNIFTY"},
        {"instrument_token": 5, "tradingsymbol": "RELIANCE24JUN3000CE", "oi": 900},
        {"instrument_token": 6, "tradingsymbol": "TCS24JUN4000CE", "oi": 800},
        {"instrument_token": 7, "tradingsymbol": "INFY24JUN1500PE", "oi": 700},
    ]
    conns = consumer.partition_instruments(instruments)

    assert len(conns) == consumer.CONNECTIONS
    conn0_symbols = {i["tradingsymbol"] for i in conns[0]}
    for index in ("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"):
        assert index in conn0_symbols


def test_partition_detects_index_by_name_field(consumer):
    instruments = [
        {"instrument_token": 1, "tradingsymbol": "NIFTY24JUN22000CE", "name": "NIFTY"},
        {"instrument_token": 2, "tradingsymbol": "ZZZ", "oi": 1},
    ]
    conns = consumer.partition_instruments(instruments)
    assert any(i["instrument_token"] == 1 for i in conns[0])


def test_partition_spreads_non_index_across_connections(consumer):
    instruments = [
        {"instrument_token": t, "tradingsymbol": f"STK{t}", "oi": t} for t in range(9)
    ]
    conns = consumer.partition_instruments(instruments)
    total = sum(len(c) for c in conns)
    assert total == 9
    # No single connection holds everything.
    assert all(len(c) > 0 for c in conns)


# ── on_ticks dedup ────────────────────────────────────────────────────────────


def test_on_ticks_skips_zero_price(consumer):
    consumer.on_ticks(None, [{"instrument_token": 1, "last_price": 0, "timestamp": 1000}])
    assert consumer.tick_count == 0


def test_on_ticks_skips_missing_token(consumer):
    consumer.on_ticks(None, [{"last_price": 100.0, "timestamp": 1000}])
    assert consumer.tick_count == 0


def test_on_ticks_dedup_blocks_same_bucket(consumer):
    mock_valkey = MagicMock()
    mock_valkey.set = MagicMock(side_effect=[True, False])
    consumer._valkey = mock_valkey

    tick = {"instrument_token": 99, "last_price": 100.0, "timestamp": 1717660800000}
    consumer.on_ticks(None, [tick, tick])
    assert consumer.tick_count == 1


def test_on_ticks_dedup_allows_different_bucket(consumer):
    mock_valkey = MagicMock()
    mock_valkey.set = MagicMock(return_value=True)
    consumer._valkey = mock_valkey

    consumer.on_ticks(
        None,
        [
            {"instrument_token": 11, "last_price": 100.0, "timestamp": 1717660800000},
            {"instrument_token": 11, "last_price": 101.0, "timestamp": 1717660800200},
        ],
    )
    assert consumer.tick_count == 2


# ── publish field mapping + key ───────────────────────────────────────────────


@pytest.mark.asyncio
async def test_publish_uses_instrument_token_bytes_key(consumer):
    await consumer.publish({"source": "kite", "last_price": 1.0}, 260105)

    consumer._producer.send.assert_awaited_once()
    _, kwargs = consumer._producer.send.call_args
    assert kwargs["key"] == (260105).to_bytes(4, "big")


@pytest.mark.asyncio
async def test_on_ticks_publishes_enriched_event(consumer):
    consumer.instruments.build_from_kite(
        [{"instrument_token": 555, "tradingsymbol": "NIFTY24JUN22000CE", "exchange": "NFO"}]
    )
    published: list[dict] = []

    async def capture(event, token):
        published.append(event)

    consumer.publish = capture
    consumer.on_ticks(
        None,
        [{"instrument_token": 555, "last_price": 350.75, "oi": 250000, "volume": 12000, "timestamp": 1717660800000}],
    )
    await asyncio.sleep(0.05)

    assert len(published) == 1
    event = published[0]
    assert event["source"] == "kite"
    assert event["tradingsymbol"] == "NIFTY24JUN22000CE"
    assert event["exchange"] == "NFO"
    assert event["last_price"] == 350.75
    assert event["open_interest"] == 250000
    assert event["volume"] == 12000


# ── failover ──────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_check_failover_activates_after_silent_threshold(consumer):
    # Last tick was long ago — simulate a silent disconnect.
    consumer._last_tick_time = 0.0
    await consumer._check_failover()

    consumer.registry.mark_unhealthy.assert_called_once_with("kite")
    consumer.upstox.connect.assert_awaited_once()
    assert consumer._upstox_active is True


@pytest.mark.asyncio
async def test_check_failover_noop_when_ticks_recent(consumer):
    import time

    consumer._last_tick_time = time.time()
    await consumer._check_failover()

    consumer.registry.mark_unhealthy.assert_not_called()
    consumer.upstox.connect.assert_not_awaited()


@pytest.mark.asyncio
async def test_activate_failover_is_idempotent(consumer):
    consumer._last_tick_time = 0.0
    await consumer.activate_upstox_failover()
    await consumer.activate_upstox_failover()

    # Second call short-circuits — mark_unhealthy + connect happen exactly once.
    consumer.registry.mark_unhealthy.assert_called_once_with("kite")
    consumer.upstox.connect.assert_awaited_once()
