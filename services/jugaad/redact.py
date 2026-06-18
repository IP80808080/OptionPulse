"""
redact — the single secret-scrubbing chokepoint for every jugaad output sink.

Every log line, ops-log row, CLI cell, and founder alert that jugaad emits is
routed through `redact()` first. The append-only audit_log makes any leak there
PERMANENT (B-CMP-2), and Pushover/Telegram/Loki are third-party sinks — so the
rule is: a secret value never leaves the process in plaintext.

Two layers:
  1. `redact(text)`  — masks secret-SHAPED substrings (base32 seeds, JWTs, long
                       opaque tokens) wherever they appear, even inside a
                       stray exception string.
  2. `redact_mapping(d)` — masks values whose KEY name looks secret
                       (password/token/totp/seed/pin/mpin/secret/key).
  3. `SecretRedactingFilter` — a logging.Filter that runs (1) on every record,
                       installed process-wide by `install_redaction()`.
"""

from __future__ import annotations

import logging
import re

_MASK = "***REDACTED***"

# Key names that should never have their value rendered.
_SECRET_KEY_RE = re.compile(
    r"(pass(word)?|secret|token|totp|seed|pin|mpin|api[_-]?key|auth|jwt|"
    r"request_token|access_token|refresh_token)",
    re.IGNORECASE,
)

# Value SHAPES that are almost certainly secret material.
_VALUE_PATTERNS: tuple[re.Pattern[str], ...] = (
    # JWT: three base64url segments separated by dots, starting eyJ
    re.compile(r"eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}"),
    # base32 TOTP seed: >=16 chars of A-Z2-7 (optionally spaced/padded)
    re.compile(r"\b[A-Z2-7]{16,}={0,6}\b"),
    # opaque long token: >=24 chars of url/base64-ish with no whitespace
    re.compile(r"\b[A-Za-z0-9_\-]{24,}\b"),
)

# A 12-hex token fingerprint (what we DO allow) must survive redaction, so we
# never mask short hex; the >=24 rule above leaves sha256[:12] untouched.


def redact(text: object) -> str:
    """Mask any secret-shaped substring. Safe to call on non-str (coerced)."""
    s = str(text)
    for pat in _VALUE_PATTERNS:
        s = pat.sub(_MASK, s)
    return s


def redact_mapping(data: dict | None) -> dict:
    """Return a copy of ``data`` with secret-keyed values masked.

    Used to build ops-log ``details`` and alert payloads. Keys that look secret
    are masked outright; remaining string values still pass through `redact()`
    in case a token leaked into a non-secret-named field.
    """
    out: dict = {}
    for key, value in (data or {}).items():
        if _SECRET_KEY_RE.search(str(key)):
            out[key] = _MASK
        elif isinstance(value, str):
            out[key] = redact(value)
        elif isinstance(value, dict):
            out[key] = redact_mapping(value)
        else:
            out[key] = value
    return out


class SecretRedactingFilter(logging.Filter):
    """Scrub formatted log messages process-wide. Defense in depth."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
            red = redact(msg)
            if red != msg:
                record.msg = red
                record.args = ()
        except Exception:
            # Never let redaction failure drop a log record.
            pass
        return True


_INSTALLED = False


def install_redaction() -> None:
    """Attach the redacting filter to the root logger and quiet HTTP debug.

    Idempotent. Forces requests/urllib3 and the broker SDK loggers to WARNING so
    they cannot dump request bodies (which carry passwords + TOTP) at DEBUG.
    """
    global _INSTALLED
    if _INSTALLED:
        return
    root = logging.getLogger()
    root.addFilter(SecretRedactingFilter())
    for noisy in (
        "urllib3",
        "requests",
        "httpx",
        "httpcore",
        "kiteconnect",
        "SmartApi",
        "fyers_apiv3",
        "dhanhq",
        "apscheduler",
    ):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    _INSTALLED = True
