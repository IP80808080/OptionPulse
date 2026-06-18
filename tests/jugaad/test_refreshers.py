"""refreshers — SDK-absent / disabled brokers never raise and never write a file."""

from __future__ import annotations

import asyncio

from services.jugaad.refreshers import build_refreshers
from services.jugaad.refreshers.base import RefreshResult


def test_build_refreshers_covers_all():
    refs = build_refreshers()
    assert set(refs) == {"kite", "upstox", "angel", "shoonya", "dhan", "fyers", "alice"}


def test_kite_headless_disabled_by_default(sandbox):
    res = asyncio.run(build_refreshers()["kite"].refresh())
    assert res.ok is False
    assert "disabled" in res.detail or "paste" in res.detail
    # nothing written
    assert not (sandbox.tokens_dir / "kite_token").exists()


def test_dhan_and_alice_monitor_only(sandbox):
    for broker in ("dhan", "alice"):
        res = asyncio.run(build_refreshers()[broker].refresh())
        assert res.ok is False
        assert "monitor-only" in res.detail


def test_fyers_disabled_without_refresh_creds(sandbox):
    res = asyncio.run(build_refreshers()["fyers"].refresh())
    assert res.ok is False
    assert not (sandbox.tokens_dir / "fyers_token").exists()


def test_self_auth_sdk_absent_is_safe(sandbox):
    # pyotp / SmartApi almost certainly absent in CI → sdk_absent, no raise.
    res = asyncio.run(build_refreshers()["angel"].refresh())
    assert isinstance(res, RefreshResult)
    assert res.ok is False


def test_upstox_seals_meta_without_sdk(sandbox):
    # Place an extended token; with upstox_client absent it should self-seal meta.
    from services.jugaad import secrets

    (sandbox.tokens_dir / "upstox_token").write_text("extended-token-value-123456")
    res = asyncio.run(build_refreshers()["upstox"].refresh())
    assert res.ok is True
    meta = secrets.read_meta("upstox_token")
    assert meta and meta["fingerprint"] == secrets.fingerprint("extended-token-value-123456")
