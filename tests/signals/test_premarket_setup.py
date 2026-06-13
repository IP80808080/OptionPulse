"""
Tests for PreMarketSetupGenerator (P2.2).

Covers the SGX gap computation + classification, the deterministic seven-field
brief, the ≤160-char WhatsApp form, the 07:45 IST weekday cron spec, delivery
fan-out (WhatsApp short + Telegram full + ClickHouse archive), and that the
compiled brief is SEBI-safe (passes the live advice-filter).
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from services.enrichment.advice_filter import FILTER
from services.signals.premarket.setup_generator import (
    WHATSAPP_MAX_CHARS,
    PreMarketSetupGenerator,
)

# Representative mock data for the five fetch results.
_SGX = {"sgx_price": 23150, "expected_gap_points": 150.0, "gap_type": "gap_up"}
_ASIA = {
    "nikkei_pct": 0.8,
    "hangseng_pct": -0.3,
    "kospi_pct": 0.5,
    "overall_asia": "mixed",
}
_PREV = {
    "prev_max_pain": 23000,
    "prev_fii_net": -1200.0,
    "prev_pcr": 0.92,
    "prev_vix": 13.5,
    "ce_wall": 23200,
    "ce_wall_oi": 45.0,
    "pe_wall": 23000,
    "pe_wall_oi": 38.0,
}
_ANN = ["RELIANCE Q4 results: net profit INR 19100Cr"]


def _gen(**kw) -> PreMarketSetupGenerator:
    return PreMarketSetupGenerator(**kw)


# ── Gap computation ──────────────────────────────────────────────────────────


def test_compute_gap_points_and_type():
    gap, gtype = PreMarketSetupGenerator.compute_gap(18150, 18000)
    assert gap == 150.0
    assert gtype == "gap_up"


def test_gap_type_thresholds():
    assert PreMarketSetupGenerator.compute_gap(18055, 18000)[1] == "gap_up"   # +55 > 50
    assert PreMarketSetupGenerator.compute_gap(17945, 18000)[1] == "gap_down"  # -55 < -50
    assert PreMarketSetupGenerator.compute_gap(18040, 18000)[1] == "flat"     # +40, |.|<50
    assert PreMarketSetupGenerator.compute_gap(18050, 18000)[1] == "flat"     # exactly 50 → flat


@pytest.mark.asyncio
async def test_fetch_sgx_nifty_computes_gap():
    gen = _gen()
    gen._http_json = _afn({"sgx_price": 18150, "nifty_last_close": 18000})
    res = await gen.fetch_sgx_nifty()
    assert res["expected_gap_points"] == 150.0
    assert res["gap_type"] == "gap_up"


# ── Brief compilation ────────────────────────────────────────────────────────


def test_compile_report_has_all_seven_fields():
    gen = _gen()
    report = gen.compile_setup_report(_SGX, _ASIA, _PREV, _ANN, "RELIANCE in focus")
    for field in ("SGX", "Asia", "Max Pain", "FII", "PCR", "VIX", "Announcements"):
        assert field in report, f"missing field: {field}"


def test_whatsapp_brief_within_160_chars():
    gen = _gen()
    # a deliberately long brief still truncates to the WhatsApp ceiling
    long_report = gen.compile_setup_report(
        _SGX, _ASIA, _PREV, ["X" * 400], "Y" * 400
    )
    short = gen.whatsapp_brief(long_report)
    assert len(short) <= WHATSAPP_MAX_CHARS


# ── Cron spec ────────────────────────────────────────────────────────────────


def test_cron_spec_is_0745_weekdays():
    assert PreMarketSetupGenerator.CRON == {
        "hour": 7,
        "minute": 45,
        "day_of_week": "mon-fri",
    }


def test_setup_schedule_registers_premarket_job():
    pytest.importorskip("apscheduler")
    from apscheduler.schedulers.asyncio import AsyncIOScheduler

    gen = _gen()
    sched = gen.setup_schedule(AsyncIOScheduler())
    job = sched.get_job("premarket_setup")
    assert job is not None
    trig = str(job.trigger)
    assert "hour='7'" in trig and "minute='45'" in trig
    assert "day_of_week='mon-fri'" in trig


# ── Delivery fan-out ─────────────────────────────────────────────────────────


def test_deliver_sends_short_to_whatsapp_full_to_telegram_and_archives():
    whatsapp = MagicMock()
    telegram = MagicMock()  # has send_message via MagicMock auto-attr
    ch = MagicMock()
    gen = _gen(whatsapp_sender=whatsapp, telegram_bot=telegram, ch_client=ch)

    report = gen.compile_setup_report(_SGX, _ASIA, _PREV, _ANN, "RELIANCE in focus")
    gen.deliver_setup(report)

    # WhatsApp gets the ≤160 short form
    wa_msg = whatsapp.send.call_args.args[0]
    assert len(wa_msg) <= WHATSAPP_MAX_CHARS
    # Telegram gets the full multi-line report
    tg_msg = telegram.send_message.call_args.args[0]
    assert "\n" in tg_msg and "PRE-MARKET SETUP" in tg_msg
    # archived to flow.alternative_data with the right source
    table, rows = ch.insert.call_args.args
    assert table == "flow.alternative_data"
    assert rows[0][1] == "PREMARKET_SETUP"
    assert json.loads(rows[0][4])["text"] == report


# ── SEBI-safe brief ──────────────────────────────────────────────────────────


def test_compiled_report_passes_advice_filter():
    gen = _gen()
    report = gen.compile_setup_report(_SGX, _ASIA, _PREV, _ANN, "RELIANCE in focus")
    result = FILTER.check(report)
    assert result.passed, f"advice-filter violations: {result.violations}"


# ── helper ───────────────────────────────────────────────────────────────────


def _afn(return_value):
    """Build an async stub that ignores its args and returns ``return_value``."""

    async def _inner(*a, **k):
        return return_value

    return _inner
