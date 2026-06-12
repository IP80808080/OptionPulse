"""
Tests for BlockDealMonitor.

Covers: window enforcement (no poll outside 08:45-09:00 IST), 5× daily-avg
notional threshold (fires at 5.1×, not at 4.9×), deal-hash dedup (same print
twice → one Kafka message), and BLOCK_DEAL tier_min=0.
"""

from __future__ import annotations

import json
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from services.ingestion.deals.block_deal_monitor import BlockDealMonitor

# ── Helpers ──────────────────────────────────────────────────────────────────


def _emitted(kafka: MagicMock) -> list[dict]:
    return [json.loads(call.args[1]) for call in kafka.send.call_args_list]


def _ch_with_avg(avg: float) -> MagicMock:
    """Mock ClickHouse client whose 5-day avg-daily-notional query returns ``avg``."""
    ch = MagicMock()
    ch.query.return_value.result_rows = [[avg]]
    return ch


def _raw(symbol="RELIANCE", qty=5_000_000, price=100, ts="2026-06-12T08:50:00"):
    return {"data": [{"symbol": symbol, "quantity": qty, "price": price, "timestamp": ts}]}


# 08:50 / 09:30 IST on a Friday (2026-06-12 is a Friday).
_IN_WINDOW = datetime(2026, 6, 12, 8, 50)
_OUT_WINDOW = datetime(2026, 6, 12, 9, 30)


# ── Window ───────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_no_poll_outside_block_window():
    mon = BlockDealMonitor()
    mon._fetch_block_deals = AsyncMock(return_value={})
    await mon.poll_block_deals(now=_OUT_WINDOW)
    mon._fetch_block_deals.assert_not_called()


@pytest.mark.asyncio
async def test_poll_inside_block_window():
    mon = BlockDealMonitor()
    mon._fetch_block_deals = AsyncMock(return_value={})
    await mon.poll_block_deals(now=_IN_WINDOW)
    mon._fetch_block_deals.assert_awaited_once()


def test_window_skips_weekend():
    mon = BlockDealMonitor()
    # 2026-06-13 is a Saturday — 08:50 is still outside the window.
    assert mon.is_in_block_window(datetime(2026, 6, 13, 8, 50)) is False


# ── Threshold ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_emits_block_deal_at_5_1x():
    kafka = MagicMock()
    # notional 5.1e8; 5-day avg 1e8 (from ClickHouse) → ratio 5.1× ≥ 5 → emit
    mon = BlockDealMonitor(ch_client=_ch_with_avg(1e8), kafka_producer=kafka)
    mon._fetch_block_deals = AsyncMock(
        return_value=_raw(qty=5_100_000, price=100)
    )
    await mon.poll_block_deals(now=_IN_WINDOW)
    events = _emitted(kafka)
    assert [e["signal_type"] for e in events] == ["BLOCK_DEAL"]
    assert events[0]["tier_min"] == 0


@pytest.mark.asyncio
async def test_no_emit_below_5x():
    kafka = MagicMock()
    # notional 4.9e8; 5-day avg 1e8 → ratio 4.9× < 5 → no emit
    mon = BlockDealMonitor(ch_client=_ch_with_avg(1e8), kafka_producer=kafka)
    mon._fetch_block_deals = AsyncMock(
        return_value=_raw(qty=4_900_000, price=100)
    )
    await mon.poll_block_deals(now=_IN_WINDOW)
    assert kafka.send.call_count == 0


# ── Dedup ────────────────────────────────────────────────────────────────────


def test_same_deal_processed_twice_emits_once():
    kafka = MagicMock()
    mon = BlockDealMonitor(kafka_producer=kafka)
    deal = {"symbol": "RELIANCE", "quantity": 5_100_000, "price": 100,
            "timestamp": "t1", "notional_inr": 5.1e8, "avg_daily_notional": 1e8}
    mon.process_deal(dict(deal))
    mon.process_deal(dict(deal))  # identical hash → deduplicated
    assert kafka.send.call_count == 1


def test_parse_block_deals_skips_zero_rows():
    deals = BlockDealMonitor.parse_block_deals(
        {"data": [
            {"symbol": "TCS", "quantity": 0, "price": 100},      # zero qty
            {"symbol": "", "quantity": 10, "price": 100},        # no symbol
            {"symbol": "INFY", "quantity": 100, "price": 1500},  # valid
        ]}
    )
    assert len(deals) == 1
    assert deals[0]["symbol"] == "INFY"
    assert deals[0]["notional_inr"] == 150000
