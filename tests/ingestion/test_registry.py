"""
Tests for MultiProviderRegistry — failover logic, health state transitions,
round_robin_tick_count, mark_unhealthy, get_primary_provider.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _make_registry():
    from services.ingestion.market_data.registry import MultiProviderRegistry

    with patch("services.ingestion.market_data.registry._health_gauge", None):
        with patch("services.ingestion.market_data.registry._errors_counter", None):
            r = MultiProviderRegistry()
    return r


def _make_mock_adapter(name: str, tick_count: int = 0) -> MagicMock:
    adapter = MagicMock()
    adapter.name = name
    adapter.tick_count = tick_count
    adapter.connect = AsyncMock()
    return adapter


# ── register ──────────────────────────────────────────────────────────────────


def test_register_adds_adapter_and_marks_healthy():
    r = _make_registry()
    adapter = _make_mock_adapter("kite")
    r.register("kite", adapter)
    assert "kite" in r.adapters
    assert r.health["kite"] is True


# ── get_primary_provider ──────────────────────────────────────────────────────


def test_get_primary_returns_kite_when_healthy():
    r = _make_registry()
    kite = _make_mock_adapter("kite")
    upstox = _make_mock_adapter("upstox")
    r.register("kite", kite)
    r.register("upstox", upstox)
    primary = r.get_primary_provider()
    assert primary is kite


def test_get_primary_returns_upstox_when_kite_unhealthy():
    r = _make_registry()
    kite = _make_mock_adapter("kite")
    upstox = _make_mock_adapter("upstox")
    r.register("kite", kite)
    r.register("upstox", upstox)
    r.health["kite"] = False
    primary = r.get_primary_provider()
    assert primary is upstox


def test_get_primary_returns_none_when_all_unhealthy():
    r = _make_registry()
    kite = _make_mock_adapter("kite")
    r.register("kite", kite)
    r.health["kite"] = False
    assert r.get_primary_provider() is None


def test_get_primary_respects_priority_order():
    r = _make_registry()

    dhan = _make_mock_adapter("dhan")
    angel = _make_mock_adapter("angel")
    r.register("dhan", dhan)
    r.register("angel", angel)
    r.health["dhan"] = True
    r.health["angel"] = True
    primary = r.get_primary_provider()
    assert primary is dhan


# ── mark_unhealthy ────────────────────────────────────────────────────────────


def test_mark_unhealthy_sets_health_false():
    r = _make_registry()
    kite = _make_mock_adapter("kite")
    r.register("kite", kite)
    with patch("services.ingestion.market_data.registry.asyncio") as mock_asyncio:
        mock_asyncio.create_task = MagicMock()
        r.mark_unhealthy("kite")
    assert r.health["kite"] is False


def test_mark_unhealthy_schedules_pushover_alert():
    r = _make_registry()
    r.configure_pushover("tok", "user")
    kite = _make_mock_adapter("kite")
    r.register("kite", kite)
    with patch("services.ingestion.market_data.registry.asyncio") as mock_asyncio:
        mock_asyncio.create_task = MagicMock()
        r.mark_unhealthy("kite")
        mock_asyncio.create_task.assert_called_once()


# ── round_robin_tick_count ────────────────────────────────────────────────────


def test_round_robin_tick_count_returns_all_adapters():
    r = _make_registry()
    kite = _make_mock_adapter("kite", tick_count=500)
    upstox = _make_mock_adapter("upstox", tick_count=200)
    r.register("kite", kite)
    r.register("upstox", upstox)
    counts = r.round_robin_tick_count()
    assert counts == {"kite": 500, "upstox": 200}


# ── start_all ─────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_start_all_calls_connect_on_all_adapters():
    r = _make_registry()
    kite = _make_mock_adapter("kite")
    upstox = _make_mock_adapter("upstox")
    r.register("kite", kite)
    r.register("upstox", upstox)

    with patch("services.ingestion.market_data.registry.asyncio.create_task"):
        await r.start_all()

    kite.connect.assert_called_once()
    upstox.connect.assert_called_once()


# ── Pushover alert (fallback when not configured) ─────────────────────────────


@pytest.mark.asyncio
async def test_alert_founder_skips_when_pushover_not_configured(caplog):
    import logging

    r = _make_registry()
    with caplog.at_level(logging.WARNING):
        await r._alert_founder("test alert")
    assert "Pushover not configured" in caplog.text
