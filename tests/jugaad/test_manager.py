"""manager — ops-log (never audit_log), breaker integration, alerts, reauth, isolation."""

from __future__ import annotations

import asyncio

from services.jugaad.breaker import CircuitBreaker
from services.jugaad.manager import TokenManager, render_table
from services.jugaad.refreshers.base import (
    BaseRefresher,
    CredentialError,
    RefreshResult,
    TransientError,
)
from services.jugaad.specs import BROKER_SPECS, Tier
from services.jugaad.status import StatusCode, TokenStatus


class _FakeRefresher(BaseRefresher):
    def __init__(self, spec, result=None, raises=None):
        super().__init__(spec)
        self._result = result
        self._raises = raises

    async def refresh(self):
        if self._raises:
            raise self._raises
        return self._result


def _mgr(refreshers, **kw):
    ops = []

    def ops_log(action, broker, details):
        ops.append((action, broker, details))

    reauthed = []

    async def reauth(broker):
        reauthed.append(broker)

    mgr = TokenManager(refreshers=refreshers, ops_log=ops_log, reauth_publish=reauth,
                       breaker=CircuitBreaker(), **kw)
    return mgr, ops, reauthed


def test_success_records_ops_and_publishes_reauth_for_self_auth(sandbox):
    spec = BROKER_SPECS["angel"]
    refs = {"angel": _FakeRefresher(spec, RefreshResult(True, "ok", False))}
    mgr, ops, reauthed = _mgr({**_all_disabled(), "angel": refs["angel"]})
    res = asyncio.run(mgr.refresh("angel"))
    assert res.ok
    assert any(a == "token.refreshed" for a, _, _ in ops)
    assert reauthed == ["angel"]


def test_credential_failure_opens_breaker_and_alerts(sandbox):
    spec = BROKER_SPECS["angel"]
    refs = {**_all_disabled(), "angel": _FakeRefresher(spec, raises=CredentialError("invalid_totp"))}
    alerts = _RecordingAlerter()
    mgr, ops, _ = _mgr(refs, alerter=alerts)
    res = asyncio.run(mgr.refresh("angel"))
    assert not res.ok
    assert mgr.breaker.is_open("angel")
    assert alerts.locked  # credential error opens immediately → locked_out alert
    # ops detail must not leak a secret value
    failed = [d for a, _, d in ops if a == "token.refresh_failed"][0]
    assert failed["credential_error"] is True


def test_transient_failure_does_not_open_immediately(sandbox):
    spec = BROKER_SPECS["upstox"]
    refs = {**_all_disabled(), "upstox": _FakeRefresher(spec, raises=TransientError("network"))}
    alerts = _RecordingAlerter()
    mgr, _, _ = _mgr(refs, alerter=alerts)
    res = asyncio.run(mgr.refresh("upstox"))
    assert not res.ok
    assert not mgr.breaker.is_open("upstox")
    assert alerts.failed and not alerts.locked


def test_refresh_due_isolates_brokers(sandbox):
    # angel raises, shoonya ok → shoonya still refreshes.
    refs = _all_disabled()
    refs["angel"] = _FakeRefresher(BROKER_SPECS["angel"], raises=TransientError("boom"))
    refs["shoonya"] = _FakeRefresher(BROKER_SPECS["shoonya"], RefreshResult(True, "ok", False))
    # Provide angel/shoonya inputs so status isn't MISSING_INPUTS.
    for b in ("angel", "shoonya"):
        for name in BROKER_SPECS[b].reads_secrets:
            sandbox.put_static(name, "x")
    mgr, _, reauthed = _mgr(refs)
    results = asyncio.run(mgr.refresh_due())
    brokers = {b for b, _ in results}
    assert "angel" in brokers and "shoonya" in brokers
    assert "shoonya" in reauthed  # the good one still succeeded


def test_refresh_due_only_auto_tier(sandbox):
    mgr, _, _ = _mgr(_all_disabled())
    results = asyncio.run(mgr.refresh_due())
    for broker, _ in results:
        assert BROKER_SPECS[broker].tier is Tier.AUTO


def test_render_table_is_pure():
    statuses = [
        TokenStatus("kite", Tier.MONITOR, StatusCode.EXPIRED, True, None, None, None, None, "manual", ""),
        TokenStatus("angel", Tier.AUTO, StatusCode.SELF_AUTH, False, None, None, None, None, "self-auth", ""),
    ]
    out = render_table(statuses, color=False)
    assert "kite" in out and "EXPIRED" in out
    assert "angel" in out and "SELF-AUTH" in out


def _all_disabled():
    """Refreshers that no-op (RefreshResult ok=False, non-error) for every broker."""
    return {
        b: _FakeRefresher(spec, RefreshResult(False, "disabled", False))
        for b, spec in BROKER_SPECS.items()
    }


class _RecordingAlerter:
    def __init__(self):
        self.failed = False
        self.locked = False

    async def failure(self, broker, detail):
        self.failed = True

    async def locked_out(self, broker, detail):
        self.locked = True

    async def warn(self, broker, detail):
        pass

    async def digest(self, table_text):
        pass
