"""redact — every secret shape masked; the 12-hex fingerprint survives."""

from __future__ import annotations

from services.jugaad import secrets
from services.jugaad.redact import redact, redact_mapping


def test_masks_base32_totp_seed():
    out = redact("seed is JBSWY3DPEHPK3PXPJBSWY3DP now")
    assert "JBSWY3DPEHPK3PXP" not in out
    assert "REDACTED" in out


def test_masks_jwt():
    jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dummysignature1234567"
    assert jwt not in redact(f"token={jwt}")


def test_masks_long_opaque_token():
    tok = "abcdEFGH1234ijklMNOP5678qrstUVWX"
    assert tok not in redact(f"access={tok}")


def test_fingerprint_survives_redaction():
    fp = secrets.fingerprint("whatever-token-value")  # 12 hex chars
    assert fp in redact(f"fingerprint={fp}")


def test_redact_mapping_masks_secret_keys():
    masked = redact_mapping({"broker": "kite", "password": "hunter2", "totp": "JBSWY3DP", "ok": True})
    assert masked["broker"] == "kite"
    assert masked["ok"] is True
    assert masked["password"] != "hunter2"
    assert masked["totp"] != "JBSWY3DP"


def test_redact_mapping_nested():
    masked = redact_mapping({"detail": {"api_key": "secretkey", "outcome": "ok"}})
    assert masked["detail"]["api_key"] != "secretkey"
    assert masked["detail"]["outcome"] == "ok"
