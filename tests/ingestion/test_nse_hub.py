"""
Tests for NSEDataHub.

Covers: 8 scheduler jobs registered with correct ids; poll_fii_dii emits
FII_CAPITULATION / FII_ACCUMULATION on the right thresholds + Nifty direction;
block-deal window enforcement (only fetches 08:45-09:00 IST); BSE insider scrape
emits one INSIDER_BUY per qualifying row; premarket stub runs without error.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from services.ingestion.nse_hub import NSEDataHub

# ── Helpers ──────────────────────────────────────────────────────────────────


def _emitted_signal_types(kafka: MagicMock) -> list[str]:
    out = []
    for call in kafka.send.call_args_list:
        payload = call.args[1]
        out.append(json.loads(payload)["signal_type"])
    return out


def _emitted_sources(kafka: MagicMock) -> list[str]:
    """B-DATA-1 provenance tags on each emitted FlowEvent (ADR-0023 / PRB-007)."""
    return [json.loads(c.args[1])["source"] for c in kafka.send.call_args_list]


def _make_hub(**kwargs) -> NSEDataHub:
    return NSEDataHub(**kwargs)


# ── setup_jobs ───────────────────────────────────────────────────────────────


def test_setup_jobs_registers_eight_jobs():
    hub = _make_hub()
    scheduler = hub.setup_jobs()
    ids = {job.id for job in scheduler.get_jobs()}
    assert len(ids) == 8
    assert ids == {
        "option_chain",
        "fii_dii",
        "india_vix",
        "premarket_setup",
        "bhavcopy_daily",
        "bse_insider",
        "block_deals_preopen",
        "bulk_deals",
    }


# ── poll_fii_dii ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_poll_fii_dii_emits_capitulation_on_heavy_sell():
    nse = MagicMock()
    nse.fii_dii = AsyncMock(return_value={"fii_net_value": -3500.0, "date": "12-Jun-2026"})
    kafka = MagicMock()
    hub = _make_hub(nse=nse, kafka_producer=kafka)

    await hub.poll_fii_dii()

    assert "FII_CAPITULATION" in _emitted_signal_types(kafka)


@pytest.mark.asyncio
async def test_poll_fii_dii_emits_accumulation_when_nifty_down():
    nse = MagicMock()
    nse.fii_dii = AsyncMock(return_value={"fii_net_value": 2500.0, "date": "12-Jun-2026"})
    valkey = MagicMock()
    valkey.get.return_value = "-0.8"  # Nifty down 0.8%
    kafka = MagicMock()
    hub = _make_hub(nse=nse, kafka_producer=kafka, valkey_client=valkey)

    await hub.poll_fii_dii()

    assert "FII_ACCUMULATION" in _emitted_signal_types(kafka)


@pytest.mark.asyncio
async def test_poll_fii_dii_no_accumulation_when_nifty_up():
    nse = MagicMock()
    nse.fii_dii = AsyncMock(return_value={"fii_net_value": 2500.0, "date": "12-Jun-2026"})
    valkey = MagicMock()
    valkey.get.return_value = "0.6"  # Nifty up — no capitulation, no accumulation
    kafka = MagicMock()
    hub = _make_hub(nse=nse, kafka_producer=kafka, valkey_client=valkey)

    await hub.poll_fii_dii()

    assert _emitted_signal_types(kafka) == []


# ── block-deal window ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_poll_block_deals_skips_outside_window():
    nse = MagicMock()
    hub = _make_hub(nse=nse)
    hub._fetch_block_deals = AsyncMock(return_value=[])

    # 09:30 IST on a Friday — outside the 08:45-09:00 block window.
    await hub.poll_block_deals(now=datetime(2026, 6, 12, 9, 30))

    hub._fetch_block_deals.assert_not_called()


@pytest.mark.asyncio
async def test_poll_block_deals_runs_inside_window():
    nse = MagicMock()
    hub = _make_hub(nse=nse)
    hub._fetch_block_deals = AsyncMock(return_value=[])

    # 08:50 IST on a Friday — inside the block window.
    await hub.poll_block_deals(now=datetime(2026, 6, 12, 8, 50))

    hub._fetch_block_deals.assert_awaited_once()


@pytest.mark.asyncio
async def test_poll_block_deals_emits_on_outsized_notional():
    nse = MagicMock()
    kafka = MagicMock()
    hub = _make_hub(nse=nse, kafka_producer=kafka)
    hub._fetch_block_deals = AsyncMock(
        return_value=[
            # notional 100*5_000_000 = 5e8 > 5 × 1e6 avg → emits
            {"symbol": "RELIANCE", "quantity": 5_000_000, "price": 100, "avg_daily_notional": 1_000_000},
            # notional 10*1000 = 1e4, below 5 × 1e6 → no emit
            {"symbol": "TCS", "quantity": 1000, "price": 10, "avg_daily_notional": 1_000_000},
        ]
    )

    await hub.poll_block_deals(now=datetime(2026, 6, 12, 8, 50))

    assert _emitted_signal_types(kafka) == ["BLOCK_DEAL"]


# ── BSE insider ──────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_scrape_bse_insider_emits_one_per_row():
    bse = MagicMock()
    bse.get_insider_trades = AsyncMock(
        return_value=[
            {"company": "RELIANCE", "insider_name": "M Ambani", "category": "Promoter", "quantity": 1000, "price": 2950.0},
            {"company": "TCS", "insider_name": "R G", "category": "Director", "quantity": 500, "price": 3800.0},
        ]
    )
    kafka = MagicMock()
    hub = _make_hub(bse_scraper=bse, kafka_producer=kafka)

    await hub.scrape_bse_insider_trades(ref_date=date(2026, 6, 12))

    assert _emitted_signal_types(kafka) == ["INSIDER_BUY", "INSIDER_BUY"]
    # B-DATA-1 (PRB-007): BSE-disclosure-derived → 'bse', never a paid-cleared source.
    assert _emitted_sources(kafka) == ["bse", "bse"]


# ── B-DATA-1 source provenance (PRB-007) ─────────────────────────────────────


@pytest.mark.asyncio
async def test_fii_signal_tagged_nse_hidden_not_paid_cleared():
    """FII signals derive from NSE-hidden FII/DII data → 'nse_hidden' (blocked from paid)."""
    from services.delivery.email.paid_alert_emailer import PAID_CLEARED_SOURCES

    nse = MagicMock()
    nse.fii_dii = AsyncMock(return_value={"fii_net_value": -5000.0})
    kafka = MagicMock()
    hub = _make_hub(nse=nse, kafka_producer=kafka)

    await hub.poll_fii_dii()

    sources = _emitted_sources(kafka)
    assert sources == ["nse_hidden"]
    assert "nse_hidden" not in PAID_CLEARED_SOURCES  # the gate would block it


# ── premarket stub ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_run_premarket_setup_no_error():
    hub = _make_hub()
    await hub.run_premarket_setup()  # must not raise
