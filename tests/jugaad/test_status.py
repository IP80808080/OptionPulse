"""status — expiry math + fingerprint cross-check across every code path."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from services.jugaad import secrets
from services.jugaad.specs import BROKER_SPECS
from services.jugaad.status import IST, StatusCode, compute_expires_at, compute_status

UTC = timezone.utc


def _write(broker_token, value, broker, exp):
    secrets.write_token(broker_token, value, broker=broker, expires_at=exp)


def test_file_token_ok_warn_expired(sandbox):
    spec = BROKER_SPECS["dhan"]  # ROLLING_TTL 24h, warn 3h
    now = datetime(2026, 6, 17, 10, 0, tzinfo=UTC)

    _write("dhan_token", "tok", "dhan", now + timedelta(hours=10))
    assert compute_status(spec, now=now).code is StatusCode.OK

    _write("dhan_token", "tok", "dhan", now + timedelta(hours=2))
    assert compute_status(spec, now=now).code is StatusCode.WARN

    _write("dhan_token", "tok", "dhan", now - timedelta(minutes=1))
    st = compute_status(spec, now=now)
    assert st.code is StatusCode.EXPIRED
    assert st.expires_in <= timedelta(0)


def test_missing_token_file(sandbox):
    spec = BROKER_SPECS["kite"]
    assert compute_status(spec).code is StatusCode.MISSING


def test_unverified_on_fingerprint_mismatch(sandbox):
    spec = BROKER_SPECS["kite"]
    exp = datetime.now(UTC) + timedelta(hours=5)
    _write("kite_token", "original", "kite", exp)
    # Simulate a hand-paste: overwrite token content without updating meta.
    (sandbox.tokens_dir / "kite_token").write_text("pasted-by-hand")
    assert compute_status(spec).code is StatusCode.UNVERIFIED


def test_self_auth_needs_inputs(sandbox):
    spec = BROKER_SPECS["angel"]
    assert compute_status(spec).code is StatusCode.MISSING_INPUTS
    for name in spec.reads_secrets:
        sandbox.put_static(name, "x")
    st = compute_status(spec)
    assert st.code is StatusCode.SELF_AUTH
    assert st.expires_at is not None


def test_locked_out_short_circuits(sandbox):
    spec = BROKER_SPECS["kite"]
    assert compute_status(spec, locked_out=True).code is StatusCode.LOCKED_OUT


def test_kite_fixed_cutoff_is_next_6am_ist(sandbox):
    spec = BROKER_SPECS["kite"]  # FIXED_IST_CUTOFF 06:00
    # issued just after midnight IST → expires same day 06:00 IST
    issued = datetime(2026, 6, 17, 0, 0, tzinfo=IST)
    exp = compute_expires_at(spec, issued)
    assert exp.astimezone(IST).hour == 6
    secrets.write_token("kite_token", "tok", broker="kite", expires_at=exp)
    # 03:00 IST same day → before the 06:00 cutoff; not expired
    now = datetime(2026, 6, 17, 3, 0, tzinfo=IST)
    st = compute_status(spec, now=now)
    assert st.code in (StatusCode.OK, StatusCode.WARN)
