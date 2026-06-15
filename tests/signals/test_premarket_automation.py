"""
Tests for PreMarketAutomation (FOUNDER.3).

Covers the production hardening layered over P2.2's PreMarketSetupGenerator:
the 60s fetch timeout falling back to neutral defaults, graceful completion when
every source raises, the B-AI-1 advice-filter gate that aborts delivery on a
directive brief, archival to flow.alternative_data, the ≤160-char WhatsApp form,
parallel WhatsApp + Telegram fan-out (sync- and async-sender agnostic), and the
07:45 IST weekday cron with a 300s misfire grace.

Async coroutines are driven via asyncio.run() inside sync test functions so the
module needs no pytest-asyncio: the CI `-k delivery/billing/auth` jobs collect
the whole tests/ tree in images without pytest-asyncio, and importing this
module must stay clean (automation.py imports APScheduler lazily, so no guard is
needed at import time).
"""

from __future__ import annotations

import asyncio
import json
from unittest.mock import MagicMock

import pytest

from services.signals.premarket import automation as auto_mod
from services.signals.premarket.automation import PreMarketAutomation
from services.signals.premarket.setup_generator import (
    WHATSAPP_MAX_CHARS,
    PreMarketSetupGenerator,
)

# Representative fetch results (mirror the P2.2 test fixtures).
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
_TRANSCRIPT = "RELIANCE in focus this morning"


def _afn(return_value):
    """Async stub that ignores its args and returns ``return_value``."""

    async def _inner(*a, **k):
        return return_value

    return _inner


def _araise(exc=RuntimeError("boom")):
    """Async stub that always raises."""

    async def _inner(*a, **k):
        raise exc

    return _inner


def _wired_generator() -> PreMarketSetupGenerator:
    """A generator whose five fetches return healthy representative data."""
    gen = PreMarketSetupGenerator()
    gen.fetch_sgx_nifty = _afn(_SGX)
    gen.fetch_overnight_asia_markets = _afn(_ASIA)
    gen.fetch_prev_day_summary = _afn(_PREV)
    gen.fetch_overnight_announcements = _afn(_ANN)
    gen.fetch_et_now_morning_transcript = _afn(_TRANSCRIPT)
    return gen


# ── Fetch timeout → safe defaults ─────────────────────────────────────────────


def test_gather_falls_back_to_defaults_on_timeout(monkeypatch):
    gen = _wired_generator()

    async def _hang(*a, **k):
        await asyncio.sleep(10)

    gen.fetch_sgx_nifty = _hang  # one slow source stalls the whole fan-out
    monkeypatch.setattr(auto_mod, "FETCH_TIMEOUT_SECONDS", 0.05)

    a = PreMarketAutomation(gen)
    sgx, asia, prev, ann, transcript = asyncio.run(a._gather_with_timeout())

    assert sgx == {} and asia == {} and prev == {}
    assert ann == [] and transcript == ""


def test_run_completes_with_default_brief_on_timeout(monkeypatch):
    gen = _wired_generator()

    async def _hang(*a, **k):
        await asyncio.sleep(10)

    gen.fetch_sgx_nifty = _hang
    monkeypatch.setattr(auto_mod, "FETCH_TIMEOUT_SECONDS", 0.05)

    whatsapp, telegram, ch = MagicMock(), MagicMock(), MagicMock()
    a = PreMarketAutomation(gen, whatsapp=whatsapp, telegram_bot=telegram, ch_client=ch)
    asyncio.run(a.run_automation())

    # A brief still ships, built from neutral defaults (SGX 0).
    tg_msg = telegram.send_message.call_args.args[0]
    assert "SGX Nifty: 0" in tg_msg
    assert whatsapp.send.called


# ── Graceful completion when every source raises ──────────────────────────────


def test_run_completes_when_all_sources_raise():
    gen = _wired_generator()
    gen.fetch_sgx_nifty = _araise()
    gen.fetch_overnight_asia_markets = _araise()
    gen.fetch_prev_day_summary = _araise()
    gen.fetch_overnight_announcements = _araise()
    gen.fetch_et_now_morning_transcript = _araise()

    whatsapp, telegram = MagicMock(), MagicMock()
    a = PreMarketAutomation(gen, whatsapp=whatsapp, telegram_bot=telegram)
    asyncio.run(a.run_automation())  # must not raise

    assert whatsapp.send.called
    assert telegram.send_message.called


# ── WhatsApp ≤160 + both channels ─────────────────────────────────────────────


def test_whatsapp_message_within_160_chars():
    gen = _wired_generator()
    whatsapp = MagicMock()
    a = PreMarketAutomation(gen, whatsapp=whatsapp, telegram_bot=MagicMock())
    asyncio.run(a.run_automation())

    wa_msg = whatsapp.send.call_args.args[0]
    assert len(wa_msg) <= WHATSAPP_MAX_CHARS


def test_both_channels_invoked():
    gen = _wired_generator()
    whatsapp, telegram = MagicMock(), MagicMock()
    a = PreMarketAutomation(gen, whatsapp=whatsapp, telegram_bot=telegram)
    asyncio.run(a.run_automation())

    assert whatsapp.send.call_count == 1
    tg_msg = telegram.send_message.call_args.args[0]
    assert "\n" in tg_msg and "PRE-MARKET SETUP" in tg_msg  # full multi-line form


def test_async_senders_are_awaited():
    """An async WhatsApp/Telegram sender is awaited, not left as a coroutine."""
    gen = _wired_generator()
    sent = {}

    class _AsyncWhatsApp:
        async def send(self, msg):
            sent["wa"] = msg
            return True

    class _AsyncTelegram:
        async def send_message(self, msg):
            sent["tg"] = msg

    a = PreMarketAutomation(gen, whatsapp=_AsyncWhatsApp(), telegram_bot=_AsyncTelegram())
    asyncio.run(a.run_automation())

    assert len(sent["wa"]) <= WHATSAPP_MAX_CHARS
    assert "PRE-MARKET SETUP" in sent["tg"]


def test_one_channel_failure_does_not_block_the_other():
    gen = _wired_generator()

    class _BadWhatsApp:
        def send(self, msg):
            raise RuntimeError("whatsapp down")

    telegram = MagicMock()
    a = PreMarketAutomation(gen, whatsapp=_BadWhatsApp(), telegram_bot=telegram)
    asyncio.run(a.run_automation())  # must not raise

    assert telegram.send_message.called


# ── ClickHouse archival ───────────────────────────────────────────────────────


def test_brief_archived_to_clickhouse():
    gen = _wired_generator()
    ch = MagicMock()
    a = PreMarketAutomation(gen, whatsapp=MagicMock(), telegram_bot=MagicMock(), ch_client=ch)
    asyncio.run(a.run_automation())

    table, rows = ch.insert.call_args.args
    assert table == "flow.alternative_data"
    row = rows[0]
    assert row[1] == "PREMARKET_SETUP"
    assert row[2] == "setup_brief"
    assert "PRE-MARKET SETUP" in json.loads(row[4])["text"]


# ── B-AI-1 advice-filter gate ─────────────────────────────────────────────────


def test_brief_passes_advice_filter():
    """The real compiled brief is descriptive and clears the live advice filter."""
    gen = _wired_generator()
    setup_text = gen.compile_setup_report(_SGX, _ASIA, _PREV, _ANN, _TRANSCRIPT)
    assert auto_mod.FILTER.check(setup_text).passed


def test_directive_brief_aborts_send_and_archive():
    """If the compiled text ever turns directive, nothing is delivered or stored."""
    gen = _wired_generator()
    gen.compile_setup_report = lambda *a, **k: "You should buy NIFTY calls now, target 24000"

    whatsapp, telegram, ch = MagicMock(), MagicMock(), MagicMock()
    a = PreMarketAutomation(gen, whatsapp=whatsapp, telegram_bot=telegram, ch_client=ch)
    asyncio.run(a.run_automation())

    assert not whatsapp.send.called
    assert not telegram.send_message.called
    assert not ch.insert.called


# ── Cron registration ─────────────────────────────────────────────────────────


def test_cron_spec_is_0745_weekdays():
    assert PreMarketAutomation.CRON == {
        "hour": 7,
        "minute": 45,
        "day_of_week": "mon-fri",
    }


def test_schedule_jobs_registers_0745_weekday_cron_with_grace():
    pytest.importorskip("apscheduler")
    from apscheduler.schedulers.asyncio import AsyncIOScheduler

    a = PreMarketAutomation(_wired_generator())
    sched = a.schedule_jobs(AsyncIOScheduler())
    job = sched.get_job("premarket_automation")

    assert job is not None
    assert job.misfire_grace_time == 300
    trig = str(job.trigger)
    assert "hour='7'" in trig and "minute='45'" in trig
    assert "day_of_week='mon-fri'" in trig
