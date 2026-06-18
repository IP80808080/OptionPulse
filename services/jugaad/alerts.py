"""
alerts — founder notifications for token health, every message redacted first.

Wraps the existing FounderAlertRouter so a failure fans out to Pushover + Telegram
+ WhatsApp (URGENT), warnings to Telegram, and the morning digest to Telegram. If
no router is wired (tests, CLI), it falls back to logging the (redacted) line.

A failure is also a dead-man's-switch concern: absence of the 06:30 digest is
itself a signal, so the daemon emits the digest unconditionally on trading days.
"""

from __future__ import annotations

import logging

from .redact import redact

log = logging.getLogger(__name__)

# Signal types the FounderAlertRouter understands (added to its PRIORITY_MAP).
SIG_FAILURE = "BROKER_TOKEN_FAILURE"   # URGENT → whatsapp+telegram+desktop
SIG_WARN = "BROKER_TOKEN_WARN"         # HIGH   → whatsapp+telegram
SIG_DIGEST = "BROKER_TOKEN_DIGEST"     # DIGEST → telegram


class JugaadAlerter:
    def __init__(self, router=None) -> None:
        self._router = router

    async def _emit(self, signal_type: str, broker: str, message: str) -> None:
        safe = redact(message)
        if self._router is None:
            log.info("jugaad alert [%s] %s: %s", signal_type, broker, safe)
            return
        event = {"signal_type": signal_type, "symbol": broker, "message": safe}
        try:
            await self._router.route(event)
        except Exception:
            log.warning("jugaad: alert routing failed for %s", broker)

    async def failure(self, broker: str, detail: str) -> None:
        await self._emit(SIG_FAILURE, broker, f"{broker} token refresh FAILED — {detail}")

    async def locked_out(self, broker: str, detail: str) -> None:
        await self._emit(
            SIG_FAILURE, broker,
            f"{broker} LOCKED OUT (circuit breaker open) — manual reset needed. {detail}",
        )

    async def warn(self, broker: str, detail: str) -> None:
        await self._emit(SIG_WARN, broker, f"{broker} token near expiry — {detail}")

    async def digest(self, table_text: str) -> None:
        await self._emit(SIG_DIGEST, "jugaad", f"Broker token status\n{table_text}")
