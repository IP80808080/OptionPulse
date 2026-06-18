"""secrets — atomic write, signed meta, confined reads, orphan sweep."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from services.jugaad import secrets


def test_atomic_write_and_read_roundtrip(sandbox):
    exp = datetime.now(timezone.utc) + timedelta(hours=12)
    meta = secrets.write_token("kite_token", "ABC123", broker="kite", expires_at=exp)
    assert secrets.read_token("kite_token") == "ABC123"
    assert meta["fingerprint"] == secrets.fingerprint("ABC123")
    assert secrets.read_meta("kite_token")["broker"] == "kite"


def test_atomic_write_replaces_and_leaves_no_temp(sandbox):
    exp = datetime.now(timezone.utc) + timedelta(hours=12)
    secrets.write_token("kite_token", "one", broker="kite", expires_at=exp)
    secrets.write_token("kite_token", "two", broker="kite", expires_at=exp)
    assert secrets.read_token("kite_token") == "two"
    leftovers = [p.name for p in sandbox.tokens_dir.iterdir() if p.name.startswith(".jugaadtmp-")]
    assert leftovers == []


def test_token_file_mode_0600(sandbox):
    exp = datetime.now(timezone.utc) + timedelta(hours=12)
    secrets.write_token("kite_token", "secretval", broker="kite", expires_at=exp)
    mode = (sandbox.tokens_dir / "kite_token").stat().st_mode & 0o777
    assert mode == 0o600


def test_read_secret_confined_rejects_traversal(sandbox):
    with pytest.raises(secrets.SecretError):
        secrets.read_secret("../escape")
    with pytest.raises(secrets.SecretError):
        secrets.read_secret("a/b")


def test_read_secret_missing_raises(sandbox):
    with pytest.raises(secrets.SecretError):
        secrets.read_secret("nope")


def test_has_secret_and_has_all(sandbox):
    sandbox.put_static("angel_api_key", "k")
    assert secrets.has_secret("angel_api_key")
    assert not secrets.has_secret("angel_totp")
    assert not secrets.has_all(("angel_api_key", "angel_totp"))
    sandbox.put_static("angel_totp", "JBSWY3DPEHPK3PXP")
    assert secrets.has_all(("angel_api_key", "angel_totp"))


def test_sweep_orphan_temps(sandbox):
    (sandbox.tokens_dir / ".jugaadtmp-abc").write_text("leftover")
    (sandbox.tokens_dir / "real_token").write_text("keep")
    assert secrets.sweep_orphan_temps() == 1
    assert not (sandbox.tokens_dir / ".jugaadtmp-abc").exists()
    assert (sandbox.tokens_dir / "real_token").exists()


def test_fingerprint_is_short_hex(sandbox):
    fp = secrets.fingerprint("anything")
    assert len(fp) == 12
    assert all(c in "0123456789abcdef" for c in fp)
