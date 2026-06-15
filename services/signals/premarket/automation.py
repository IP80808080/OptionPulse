"""
PreMarketAutomation — production-hardened pre-market brief pipeline (FOUNDER.3).

P2.2's :class:`PreMarketSetupGenerator` knows how to fetch the overnight context
and compile a deterministic, descriptive-only brief. This module wraps that
generator with the production hardening the founder's daily run needs:

* a hard 60s ceiling on the parallel fetch fan-out (``asyncio.wait_for``), so a
  single slow upstream can never delay the open-bell delivery — on timeout we
  fall back to neutral defaults and still ship a brief (B-AI-2 in spirit);
* a B-AI-1 advice-filter gate on the compiled text *before* any delivery, so a
  new execution path can never leak directive language to the founder's
  channels (the brief text itself is unchanged from the filter-tested P2.2
  ``compile_setup_report``, but the gate makes the guarantee defence-in-depth);
* archival of every brief to ``flow.alternative_data`` (a plain MergeTree table,
  not an append-only compliance table — B-CMP-2 untouched);
* parallel WhatsApp (≤160 char) + Telegram delivery that is agnostic to whether
  the injected senders are sync or async, so the same code drives the real
  founder senders (``WhatsAppSender.send`` is sync) and async test doubles;
* an APScheduler job at 07:45 IST on weekdays with a 5-minute misfire grace, so
  a restart near the trigger still runs the brief instead of skipping the day.

Tier 0, founder-only: delivery targets the founder's own WhatsApp number and
Telegram chat — no subscriber of any other tier is ever a recipient, so no
tier-gating (B-CMP-3) is implicated. All secrets stay inside the injected
sender classes; this module reads none (B-SEC-1). APScheduler is imported lazily
inside :meth:`schedule_jobs` so importing this module (and its tests) needs only
the standard library plus the already-import-safe generator and advice filter.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import logging

from services.enrichment.advice_filter import FILTER
from services.signals.premarket.setup_generator import (
    IST,
    PreMarketSetupGenerator,
    _now_ist,
)

log = logging.getLogger(__name__)

FETCH_TIMEOUT_SECONDS = 60.0   # abort the whole fan-out if it overruns the open
MISFIRE_GRACE_SECONDS = 300    # run up to 5 min late if the system was down


async def _maybe_await(result):
    """Await ``result`` if it is awaitable; otherwise return it as-is.

    Lets the same delivery path drive a sync sender (``WhatsAppSender.send``
    returns ``bool``) and an async one (a coroutine) without branching at the
    call site.
    """
    if inspect.isawaitable(result):
        return await result
    return result


class PreMarketAutomation:
    """Schedules and runs the founder's hardened 08:00 IST pre-market brief."""

    # 07:45 IST weekday fetch → delivery by 08:00. Exposed as data so the cron
    # spec can be asserted without importing APScheduler.
    CRON = {"hour": 7, "minute": 45, "day_of_week": "mon-fri"}

    def __init__(
        self,
        setup_generator: PreMarketSetupGenerator,
        whatsapp: object = None,
        telegram_bot: object = None,
        ch_client: object = None,
    ) -> None:
        self._gen = setup_generator
        self._whatsapp = whatsapp
        self._telegram = telegram_bot
        self._ch = ch_client

    # ── Scheduling ───────────────────────────────────────────────────────────

    def schedule_jobs(self, scheduler: object) -> object:
        """Register :meth:`run_automation` at 07:45 IST Mon-Fri with misfire grace."""
        from apscheduler.triggers.cron import CronTrigger  # type: ignore[import]

        scheduler.add_job(  # type: ignore[union-attr]
            self.run_automation,
            trigger=CronTrigger(timezone=IST, **self.CRON),
            id="premarket_automation",
            misfire_grace_time=MISFIRE_GRACE_SECONDS,
        )
        return scheduler

    # ── Orchestration ────────────────────────────────────────────────────────

    async def run_automation(self) -> None:
        """Fetch (≤60s) → compile → advice-gate → archive → deliver, all hardened."""
        sgx, asia, prev, announcements, transcript = await self._gather_with_timeout()
        setup_text = self._gen.compile_setup_report(
            sgx, asia, prev, announcements, transcript
        )

        # B-AI-1 gate: never deliver a brief that trips the advice filter.
        result = FILTER.check(setup_text)
        if not result.passed:
            log.error(
                "premarket brief tripped advice-filter; delivery aborted: %s",
                result.violations,
            )
            return

        self._archive_brief(setup_text)
        await self._deliver(setup_text)
        log.info("pre-market brief delivered at %s", _now_ist())

    async def _gather_with_timeout(self) -> tuple:
        """Run the five fetches in parallel under a hard timeout; defaults on overrun."""
        g = self._gen
        try:
            results = await asyncio.wait_for(
                asyncio.gather(
                    g.fetch_sgx_nifty(),
                    g.fetch_overnight_asia_markets(),
                    g.fetch_prev_day_summary(),
                    g.fetch_overnight_announcements(),
                    g.fetch_et_now_morning_transcript(),
                    return_exceptions=True,
                ),
                timeout=FETCH_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            log.warning(
                "premarket fetch exceeded %ss; using neutral defaults",
                FETCH_TIMEOUT_SECONDS,
            )
            return ({}, {}, {}, [], "")

        sgx, asia, prev, announcements, transcript = results
        ok = PreMarketSetupGenerator._ok
        return (
            ok(sgx, {}),
            ok(asia, {}),
            ok(prev, {}),
            ok(announcements, []),
            ok(transcript, ""),
        )

    # ── Archival ─────────────────────────────────────────────────────────────

    def _archive_brief(self, setup_text: str) -> None:
        """Best-effort archive of the brief to flow.alternative_data (MergeTree)."""
        if self._ch is None:
            return
        try:
            self._ch.insert(  # type: ignore[union-attr]
                "flow.alternative_data",
                [[
                    str(_now_ist().date()),
                    "PREMARKET_SETUP",
                    "setup_brief",
                    0.0,
                    json.dumps({"text": setup_text}),
                ]],
            )
        except Exception as exc:
            log.warning("premarket brief archive failed: %s", exc)

    # ── Delivery ─────────────────────────────────────────────────────────────

    async def _deliver(self, setup_text: str) -> None:
        """Parallel WhatsApp (≤160 char) + Telegram (full) delivery, fault-isolated."""
        short = self._gen.whatsapp_brief(setup_text)  # reuse P2.2 ≤160-char form
        await asyncio.gather(
            self._send_whatsapp(short),
            self._send_telegram(setup_text),
            return_exceptions=True,
        )

    async def _send_whatsapp(self, short: str) -> None:
        if self._whatsapp is None:
            return
        try:
            await _maybe_await(self._whatsapp.send(short))  # type: ignore[union-attr]
        except Exception as exc:
            log.warning("premarket whatsapp send failed: %s", exc)

    async def _send_telegram(self, setup_text: str) -> None:
        if self._telegram is None or not hasattr(self._telegram, "send_message"):
            return
        try:
            await _maybe_await(self._telegram.send_message(setup_text))  # type: ignore[union-attr]
        except Exception as exc:
            log.warning("premarket telegram send failed: %s", exc)
