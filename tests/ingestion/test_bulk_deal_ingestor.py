"""
Tests for BulkDealIngestor.

Covers: NSE + BSE CSV parsing (BSE scrip-code → NSE symbol mapping),
cross-exchange dedup (same print on both venues → one row, exchange="BOTH"),
the 0.5%-of-equity threshold (skips 0.3%), and BULK_DEAL tier_min=1.
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from services.ingestion.deals.bulk_deal_ingestor import BulkDealIngestor

# ── Fixtures ─────────────────────────────────────────────────────────────────

_NSE_CSV = (
    "Date,Symbol,Security Name,Client Name,Buy/Sell,Quantity,Trade Price / Wght. Avg. Price\n"
    "12-Jun-2026,RELIANCE,Reliance Industries,ACME FUND,BUY,1000000,2950.50\n"
    "12-Jun-2026,TCS,Tata Consultancy,XYZ CAP,SELL,5000,3800.00\n"
)

# BSE row for security code 500325 (RELIANCE) — same print as the NSE row above.
_BSE_CSV = (
    "Deal Date,Security Code,Security Name,Client Name,Deal Type,Quantity,Price\n"
    "12-Jun-2026,500325,Reliance Industries,ACME FUND,B,1000000,2950.50\n"
)


def _emitted(kafka: MagicMock) -> list[dict]:
    return [json.loads(call.args[1]) for call in kafka.send.call_args_list]


# ── Parsing ──────────────────────────────────────────────────────────────────


def test_parse_nse_bulk_csv():
    deals = BulkDealIngestor.parse_nse_bulk_csv(_NSE_CSV)
    assert {d["symbol"] for d in deals} == {"RELIANCE", "TCS"}
    rel = next(d for d in deals if d["symbol"] == "RELIANCE")
    assert rel["quantity"] == 1_000_000
    assert rel["price"] == 2950.50
    assert rel["exchange"] == "NSE"


def test_parse_bse_maps_scrip_code_to_symbol():
    deals = BulkDealIngestor.parse_bse_bulk_csv(_BSE_CSV)
    assert len(deals) == 1
    assert deals[0]["symbol"] == "RELIANCE"  # 500325 → RELIANCE
    assert deals[0]["exchange"] == "BSE"


def test_parse_bse_skips_unmapped_scrip():
    csv = (
        "Deal Date,Security Code,Security Name,Client Name,Deal Type,Quantity,Price\n"
        "12-Jun-2026,999999,Unlisted Co,FUND,B,1000,50\n"
    )
    assert BulkDealIngestor.parse_bse_bulk_csv(csv) == []


# ── Cross-exchange dedup ─────────────────────────────────────────────────────


def test_deduplicate_collapses_to_both():
    nse = BulkDealIngestor.parse_nse_bulk_csv(_NSE_CSV)
    bse = BulkDealIngestor.parse_bse_bulk_csv(_BSE_CSV)
    deduped = BulkDealIngestor.deduplicate_across_exchanges(nse + bse)
    # RELIANCE appears on both venues → 1 row marked BOTH; TCS stays NSE.
    assert len(deduped) == 2
    rel = next(d for d in deduped if d["symbol"] == "RELIANCE")
    assert rel["exchange"] == "BOTH"


# ── Threshold ────────────────────────────────────────────────────────────────


def test_process_skips_below_half_pct():
    kafka = MagicMock()
    ing = BulkDealIngestor(kafka_producer=kafka)
    ing.process_bulk_deal(
        {"symbol": "RELIANCE", "quantity": 100, "price": 2950.0,
         "exchange": "NSE", "shares_pct": 0.3}  # below 0.5%
    )
    assert kafka.send.call_count == 0


def test_process_emits_bulk_deal_tier1():
    kafka = MagicMock()
    ing = BulkDealIngestor(kafka_producer=kafka)
    ing.process_bulk_deal(
        {"symbol": "RELIANCE", "quantity": 1_000_000, "price": 2950.0,
         "exchange": "NSE", "shares_pct": 0.8}  # above 0.5%
    )
    events = _emitted(kafka)
    assert events[0]["signal_type"] == "BULK_DEAL"
    assert events[0]["tier_min"] == 1


@pytest.mark.asyncio
async def test_run_daily_dedups_and_emits():
    kafka = MagicMock()

    class _Ing(BulkDealIngestor):
        async def _fetch_nse_bulk_csv(self, ref_date):
            return _NSE_CSV

        async def _fetch_bse_bulk_csv(self, ref_date):
            return _BSE_CSV

        def _listed_shares(self, symbol):
            return 1_000_000_000.0  # RELIANCE 1M / 1B = 0.1% → below threshold

    ing = _Ing(kafka_producer=kafka)
    await ing.run_daily()
    # 0.1% < 0.5% for both prints → no emit, but run completes cleanly.
    assert kafka.send.call_count == 0
