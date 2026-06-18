"""
manager — orchestrates status, refresh, breaker, ops-log, reauth, and alerts.

Responsibilities:
  * status_all() — pure fs read of every broker (no SDK, no DB).
  * refresh(broker) — breaker-gated single-broker refresh; classifies the failure
    (credential vs transient) so the breaker reacts correctly; records to the
    ops log (NOT audit_log — B-CMP-2); publishes a reauth signal on success so the
    live adapter picks up a new token / re-logs in; alerts on failure/lockout.
  * refresh_due() — per-broker ISOLATED refresh of the AUTO-tier brokers that are
    WARN/EXPIRED/SELF-AUTH/UNVERIFIED. One broker's failure never starves another.

The ops log is a plain callable(action, broker, details). Default = redacted
logger. A DB-backed ops store can be injected; a logging failure must never abort
a refresh.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Union

from .alerts import JugaadAlerter
from .breaker import CircuitBreaker
from .redact import redact, redact_mapping
from .refreshers import CredentialError, RefreshResult, TransientError, build_refreshers
from .specs import BROKER_ORDER, BROKER_SPECS, Tier
from .status import (
    DUE_CODES,
    StatusCode,
    TokenStatus,
    compute_status,
    humanize,
    now_utc,
)

log = logging.getLogger(__name__)

OpsLog = Callable[[str, str, dict], None]
ReauthPublish = Union[Callable[[str], Awaitable[None]], Callable[[str], None]]  # 3.9-safe (runtime alias)


def _default_ops_log(action: str, broker: str, details: dict) -> None:
    log.info("jugaad.ops %s broker=%s %s", action, broker, redact_mapping(details))


class TokenManager:
    def __init__(
        self,
        *,
        specs=None,
        refreshers=None,
        alerter: JugaadAlerter | None = None,
        breaker: CircuitBreaker | None = None,
        ops_log: OpsLog | None = None,
        reauth_publish: ReauthPublish | None = None,
        now=None,
    ) -> None:
        self.specs = specs or BROKER_SPECS
        self.refreshers = refreshers or build_refreshers(self.specs)
        self.alerter = alerter or JugaadAlerter()
        self.breaker = breaker or CircuitBreaker()
        self.ops_log = ops_log or _default_ops_log
        self.reauth_publish = reauth_publish
        self._now = now or now_utc

    # ── status ────────────────────────────────────────────────────────────────

    def _ordered_brokers(self) -> list[str]:
        ordered = [b for b in BROKER_ORDER if b in self.specs]
        extra = [b for b in self.specs if b not in BROKER_ORDER]
        return ordered + extra

    def status_all(self) -> list[TokenStatus]:
        now = self._now()
        out: list[TokenStatus] = []
        for broker in self._ordered_brokers():
            locked = self.breaker.is_open(broker)
            out.append(compute_status(self.specs[broker], now=now, locked_out=locked))
        return out

    # ── refresh ───────────────────────────────────────────────────────────────

    async def refresh(self, broker: str, *, force: bool = False) -> RefreshResult:
        spec = self.specs.get(broker)
        if spec is None:
            return RefreshResult(False, f"unknown broker: {broker}", False)

        if not force and not self.breaker.allow(broker):
            return RefreshResult(False, f"{broker}: breaker open / backing off", False)

        refresher = self.refreshers[broker]
        try:
            result = await refresher.refresh()
        except CredentialError as exc:
            return await self._on_failure(broker, str(exc), credential=True)
        except TransientError as exc:
            return await self._on_failure(broker, str(exc), credential=False)
        except Exception as exc:  # unexpected → treat as transient, never raise out
            return await self._on_failure(broker, type(exc).__name__, credential=False)

        if result.ok:
            self.breaker.record_success(broker)
            self.ops_log("token.refreshed", broker, {
                "outcome": "ok", "rotated": result.rotated,
                "fingerprint": result.fingerprint, "detail": result.detail,
            })
            if result.rotated or spec.is_self_auth:
                await self._publish_reauth(broker)
        else:
            # Non-error outcome (sdk-absent / disabled / monitor-only). Not a
            # breaker failure; just record it.
            self.ops_log("token.skipped", broker, {"outcome": "noop", "detail": result.detail})
        return result

    async def _on_failure(self, broker: str, error: str, *, credential: bool) -> RefreshResult:
        safe = redact(error)
        rec = self.breaker.record_failure(broker, credential_error=credential, error=safe)
        self.ops_log("token.refresh_failed", broker, {
            "outcome": "fail", "credential_error": credential,
            "consecutive_failures": rec.consecutive_failures, "detail": safe,
        })
        if rec.open:
            await self.alerter.locked_out(broker, safe)
        else:
            await self.alerter.failure(broker, safe)
        return RefreshResult(False, f"{broker}: {safe}", False)

    async def _publish_reauth(self, broker: str) -> None:
        if self.reauth_publish is None:
            return
        try:
            res = self.reauth_publish(broker)
            if hasattr(res, "__await__"):
                await res
        except Exception:
            log.warning("jugaad: reauth publish failed for %s", broker)

    # ── batch ─────────────────────────────────────────────────────────────────

    async def refresh_due(self) -> list[tuple[str, RefreshResult]]:
        """Refresh AUTO-tier brokers that need it. Per-broker isolated."""
        now = self._now()
        out: list[tuple[str, RefreshResult]] = []
        for broker, spec in self.specs.items():
            if spec.tier is not Tier.AUTO:
                continue
            status = compute_status(spec, now=now, locked_out=self.breaker.is_open(broker))
            if status.code is StatusCode.LOCKED_OUT or status.code is StatusCode.MISSING_INPUTS:
                continue
            # Self-auth brokers are validated daily; file-token only when due.
            due = spec.is_self_auth or status.code in DUE_CODES
            if not due:
                continue
            try:
                result = await self.refresh(broker)
            except Exception as exc:  # belt-and-braces; refresh() shouldn't raise
                result = RefreshResult(False, f"{broker}: {type(exc).__name__}", False)
                log.warning("jugaad: refresh_due isolated failure for %s", broker)
            out.append((broker, result))
        return out

    # ── rendering ──────────────────────────────────────────────────────────────

    def status_table(self, *, color: bool = False) -> str:
        return render_table(self.status_all(), color=color)


_CODE_COLOR = {
    StatusCode.OK: "green",
    StatusCode.WARN: "yellow",
    StatusCode.EXPIRED: "red",
    StatusCode.UNVERIFIED: "red",
    StatusCode.MISSING: "red",
    StatusCode.MISSING_INPUTS: "red",
    StatusCode.SELF_AUTH: "cyan",
    StatusCode.LOCKED_OUT: "red",
}


def render_table(statuses: list[TokenStatus], *, color: bool = False) -> str:
    """Pure renderer — testable without fs/SDK. ``color`` uses click.style if available."""

    def paint(text: str, code: StatusCode) -> str:
        if not color:
            return text
        try:
            import click

            return click.style(text, fg=_CODE_COLOR.get(code, "white"))
        except Exception:
            return text

    header = f"{'BROKER':<9} {'TIER':<8} {'STATUS':<14} {'EXPIRES-IN':<12} {'TOKEN':<6} SOURCE"
    rows = [header, "-" * len(header)]
    for s in statuses:
        tok = "yes" if s.has_token else ("n/a" if s.code is StatusCode.SELF_AUTH else "no")
        status_cell = paint(f"{s.code.value:<14}", s.code)  # pad first, then paint
        line = (
            f"{s.broker:<9} {s.tier.value:<8} {status_cell} "
            f"{humanize(s.expires_in):<12} {tok:<6} {s.source or '—'}"
        )
        rows.append(line)
    return "\n".join(rows)


# Re-export for the daemon/CLI.
__all__ = ["TokenManager", "render_table"]
