"""
daemon — the always-on jugaad process.

Schedule (Asia/Kolkata, weekdays, holiday-gated):
  * 06:15  pre_market_refresh — refresh AUTO-tier brokers that are due, before the
           06:00 Kite cutoff matters and well before the 09:15 open.
  * 06:30  morning_digest — render the status table and route it to the founder
           (Telegram). Its ABSENCE is itself the dead-man's-switch signal.

Robustness:
  * misfire_grace_time=3600 + coalesce + max_instances=1 so a restart anytime
    before ~07:15 still refreshes, and a restart loop can't fire a storm.
  * STARTUP RECONCILIATION runs immediately on boot (don't wait for the cron tick).
  * Orphan temp files swept; redaction installed; calendar coverage asserted.
  * Holidays skip the run (don't burn logins → lockout).

Builds the FounderAlertRouter from whatever secrets are present; missing channels
just degrade (a None sender is skipped by the router).
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime

from .alerts import JugaadAlerter
from .calendar import assert_calendar_covers, should_refresh_on
from .manager import TokenManager
from .reauth import ReauthPublisher
from .redact import install_redaction
from .secrets import sweep_orphan_temps
from .status import IST

log = logging.getLogger(__name__)

try:
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from apscheduler.triggers.cron import CronTrigger
except Exception:  # pragma: no cover - scheduler optional
    AsyncIOScheduler = None
    CronTrigger = None


def _today_ist() -> date:
    return datetime.now(IST).date()


def build_router():
    """Best-effort FounderAlertRouter from available secrets. Returns None if none."""
    try:
        from services.delivery.founder.pushover import PushoverSender
        from services.delivery.founder.router import FounderAlertRouter
        from services.delivery.founder.telegram_bot import FounderTelegramBot
        from services.delivery.founder.whatsapp import WhatsAppSender
    except Exception:
        return None
    try:
        return FounderAlertRouter(
            whatsapp=WhatsAppSender(),
            telegram_bot=FounderTelegramBot(),
            pushover=PushoverSender(),
        )
    except Exception:
        # Constructors don't read secrets until send; if even construction fails,
        # fall back to no router (alerts log instead).
        return None


class JugaadDaemon:
    def __init__(self, manager: TokenManager | None = None) -> None:
        if manager is None:
            publisher = ReauthPublisher()
            manager = TokenManager(
                alerter=JugaadAlerter(build_router()),
                reauth_publish=publisher.publish,
            )
        self.manager = manager
        self._scheduler = None

    async def pre_market_refresh(self) -> None:
        today = _today_ist()
        if not should_refresh_on(today):
            log.info("jugaad: %s is not a trading day — skipping pre-market refresh", today)
            return
        results = await self.manager.refresh_due()
        for broker, res in results:
            log.info("jugaad: pre-market %s → ok=%s %s", broker, res.ok, res.detail)

    async def morning_digest(self) -> None:
        table = self.manager.status_table(color=False)
        await self.manager.alerter.digest(table)
        log.info("jugaad: morning digest sent")

    def health(self) -> dict:
        """Per-broker snapshot for a health probe / Prometheus scrape."""
        return {
            s.broker: {
                "status": s.code.value,
                "tier": s.tier.value,
                "expires_at": s.expires_at.isoformat() if s.expires_at else None,
                "has_token": s.has_token,
            }
            for s in self.manager.status_all()
        }

    async def startup_reconcile(self) -> None:
        sweep_orphan_temps()
        log.info("jugaad: startup reconciliation")
        await self.pre_market_refresh()

    def _build_scheduler(self):
        sched = AsyncIOScheduler(timezone="Asia/Kolkata")
        common = dict(misfire_grace_time=3600, coalesce=True, max_instances=1)
        sched.add_job(
            self.pre_market_refresh,
            CronTrigger(hour=6, minute=15, day_of_week="mon-fri", timezone="Asia/Kolkata"),
            id="pre_market_refresh", **common,
        )
        sched.add_job(
            self.morning_digest,
            CronTrigger(hour=6, minute=30, day_of_week="mon-fri", timezone="Asia/Kolkata"),
            id="morning_digest", **common,
        )
        return sched

    async def run(self) -> None:
        install_redaction()
        assert_calendar_covers(_today_ist().year)
        if AsyncIOScheduler is None or CronTrigger is None:
            log.error("jugaad: APScheduler not installed — daemon cannot run")
            return
        await self.startup_reconcile()
        self._scheduler = self._build_scheduler()
        self._scheduler.start()
        log.info("jugaad daemon started — jobs: pre_market_refresh@06:15, morning_digest@06:30 IST")
        await asyncio.Event().wait()  # run forever
