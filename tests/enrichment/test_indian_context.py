"""
Tests for IndianContextEnricher (P2.1).

Covers parallel fan-out via asyncio.gather, per-field failure isolation (one
sub-enricher raising never drops the other 13 fields), the index vs stock
branches, IV-rank bounds, ClickHouse-backed counts/lists, and that the
flattened EnrichedEvent always carries every context key (no KeyError).
"""

from __future__ import annotations

import json

import pytest

from services.enrichment.indian_context import (
    EnrichedEvent,
    IndianContextEnricher,
)

# ── Test doubles ─────────────────────────────────────────────────────────────


class _Result:
    def __init__(self, rows):
        self.result_rows = rows


class FakeCH:
    """ClickHouse stub: routes a query to canned rows by SQL substring."""

    def __init__(self, routes: dict[str, list]):
        self._routes = routes
        self.calls: list[str] = []

    def query(self, sql, parameters=None):
        self.calls.append(sql)
        for needle, rows in self._routes.items():
            if needle in sql:
                return _Result(rows)
        return _Result([])


class FakeValkey:
    def __init__(self, data: dict):
        self._data = data

    def get(self, key):
        return self._data.get(key)


def _event(**over) -> dict:
    base = {
        "symbol": "RELIANCE",
        "underlying_index": "NIFTY",
        "expiry_date": "2026-06-25",
        "option_type": "CE",
        "strike": 2500.0,
        "is_index": False,
        "signal_type": "OI_SPIKE",
        "tier_min": 0,
    }
    base.update(over)
    return base


# ── Parallel fan-out + failure isolation ─────────────────────────────────────


@pytest.mark.asyncio
async def test_enrich_populates_all_context_fields():
    valkey = FakeValkey(
        {
            "live:vix": "13.5",
            "live:spot:NIFTY": "23150.0",
            "live:pcr:NIFTY": "0.92",
            "live:fii_net:today": "-1200.0",
        }
    )
    enr = IndianContextEnricher(valkey=valkey)  # no CH → CH fields neutral
    out = await enr.enrich(_event())
    d = out.to_dict()
    # base passthrough + every context key present (no KeyError)
    for key in (
        "signal_type",
        "india_vix_at_signal",
        "nifty_level_at_signal",
        "pcr_at_signal",
        "fii_net_today",
        "max_pain_at_signal",
        "iv_rank_at_signal",
        "earnings_proximity_days",
        "insider_activity_30d",
        "sector_fii_net_today",
        "delivery_pct_30d_avg",
        "youtube_mentions_7d",
        "bulk_block_7d",
        "historical_pattern",
    ):
        assert key in d
    assert d["india_vix_at_signal"] == 13.5
    assert d["pcr_at_signal"] == 0.92
    assert d["fii_net_today"] == -1200.0


@pytest.mark.asyncio
async def test_one_field_failure_does_not_block_others():
    enr = IndianContextEnricher(
        valkey=FakeValkey({"live:vix": "13.5"})
    )

    async def boom(event):
        raise RuntimeError("earnings source down")

    enr.get_earnings_proximity = boom  # one sub-enricher raises

    out = await enr.enrich(_event())
    d = out.to_dict()
    # the failed field falls back to its dataclass default …
    assert d["earnings_proximity_days"] is None
    # … and the other fields are still present and correct
    assert d["india_vix_at_signal"] == 13.5


# ── IV rank bounds ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_iv_rank_between_0_and_100():
    ch = FakeCH(
        {
            "ORDER BY snapshot_time DESC LIMIT 1": [[18.0]],  # current iv
            "min(iv), max(iv)": [[10.0, 30.0]],               # 52w range
        }
    )
    enr = IndianContextEnricher(ch_client=ch)
    res = await enr.get_iv_rank(_event())
    # (18-10)/(30-10)*100 = 40
    assert res["iv_rank_at_signal"] == pytest.approx(40.0)
    assert 0.0 <= res["iv_rank_at_signal"] <= 100.0


@pytest.mark.asyncio
async def test_iv_rank_none_for_non_option_event():
    enr = IndianContextEnricher(ch_client=FakeCH({}))
    res = await enr.get_iv_rank(_event(option_type=""))
    assert res["iv_rank_at_signal"] is None


# ── ClickHouse-backed counts / lists ─────────────────────────────────────────


@pytest.mark.asyncio
async def test_youtube_mentions_count_from_clickhouse():
    ch = FakeCH({"count() FROM flow.youtube_mentions": [[5]]})
    enr = IndianContextEnricher(ch_client=ch)
    res = await enr.get_youtube_mentions(_event())
    assert res["youtube_mentions_7d"] == 5


@pytest.mark.asyncio
async def test_bulk_block_7d_returns_json_list():
    ch = FakeCH(
        {
            "source IN ('NSE_BLOCK', 'BSE_BULK')": [
                ["2026-06-10", "NSE_BLOCK", 5.0e8],
                ["2026-06-08", "BSE_BULK", 3.0e8],
            ]
        }
    )
    enr = IndianContextEnricher(ch_client=ch)
    res = await enr.get_bulk_block_7d(_event())
    items = json.loads(res["bulk_block_7d"])
    assert len(items) == 2
    assert items[0]["type"] == "NSE_BLOCK"
    assert items[0]["notional_inr"] == 5.0e8


# ── Index vs stock branches ──────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_historical_pattern_empty_for_index_event():
    # index event with no single strike → no per-strike history
    enr = IndianContextEnricher(ch_client=FakeCH({}))
    res = await enr.get_historical_pattern(
        _event(is_index=True, strike=0.0, option_type="")
    )
    assert json.loads(res["historical_pattern"]) == []


# NOTE: name deliberately avoids the substring "delivery" — the CI "Lint —
# delivery" job runs `pytest -k delivery` WITHOUT pytest-asyncio, so any async
# test whose name matches `-k delivery` would be selected there and error.
@pytest.mark.asyncio
async def test_index_event_skips_per_stock_eod_field():
    enr = IndianContextEnricher(ch_client=FakeCH({"delivery_30d_avg": [[55.0]]}))
    res = await enr.get_delivery_avg(_event(is_index=True))
    assert res["delivery_pct_30d_avg"] is None


@pytest.mark.asyncio
async def test_insider_activity_empty_for_index():
    enr = IndianContextEnricher(ch_client=FakeCH({}))
    res = await enr.get_insider_activity(_event(is_index=True))
    assert res["insider_activity_30d"] == "[]"


# ── Sector FII net ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_sector_fii_net_uses_sector_map():
    ch = FakeCH({"sum(fii_net_value)": [[-650.0]]})
    enr = IndianContextEnricher(ch_client=ch)
    # RELIANCE maps to ENERGY in the shared sector map
    res = await enr.get_sector_fii_net(_event(symbol="RELIANCE"))
    assert res["sector_fii_net_today"] == -650.0


@pytest.mark.asyncio
async def test_sector_fii_net_none_for_unmapped_symbol():
    enr = IndianContextEnricher(ch_client=FakeCH({}))
    res = await enr.get_sector_fii_net(_event(symbol="SOME_UNLISTED_PENNY"))
    assert res["sector_fii_net_today"] is None


# ── No-deps degradation ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_enrich_with_no_backends_still_returns_full_event():
    enr = IndianContextEnricher()  # no valkey, no CH
    out = await enr.enrich(_event())
    assert isinstance(out, EnrichedEvent)
    d = out.to_dict()
    assert d["signal_type"] == "OI_SPIKE"          # base preserved
    assert d["india_vix_at_signal"] is None         # neutral
    assert d["youtube_mentions_7d"] == 0
    assert d["insider_activity_30d"] == "[]"
