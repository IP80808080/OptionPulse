"""
status — compute time-to-expiry per broker, purely from the filesystem.

NEVER trusts mtime (destroyed by `printf >` hacks, docker cp, rebuilds, even by
os.replace). The truth is the signed sidecar `<token>.meta.json`:
  * expiry = the absolute wall-clock `expires_at` recorded at write time
  * a fingerprint cross-check catches a token that was pasted by hand without us
    updating the meta → status UNVERIFIED instead of a silent stale "OK".

This module does only fs reads + arithmetic; it is a pure function of (spec, now)
and the token dir, so the CLI renders it with no DB and no SDK.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from . import secrets
from .specs import ExpiryKind, Tier, TokenSpec

IST = timezone(timedelta(hours=5, minutes=30))


class StatusCode(enum.Enum):
    OK = "OK"                       # fresh, verified
    WARN = "WARN"                   # within warn_before of expiry
    EXPIRED = "EXPIRED"             # past expiry
    UNVERIFIED = "UNVERIFIED"       # token present but meta missing/mismatched
    MISSING = "MISSING"             # file-token broker with no token file
    MISSING_INPUTS = "MISSING-INPUTS"  # required credentials absent
    SELF_AUTH = "SELF-AUTH"         # adapter logs in on connect; nothing to store
    LOCKED_OUT = "LOCKED-OUT"       # circuit breaker open, awaiting human


# Codes that mean "act now".
DUE_CODES = frozenset({StatusCode.WARN, StatusCode.EXPIRED, StatusCode.UNVERIFIED, StatusCode.MISSING})


@dataclass(frozen=True)
class TokenStatus:
    broker: str
    tier: Tier
    code: StatusCode
    has_token: bool
    issued_at: datetime | None
    expires_at: datetime | None
    expires_in: timedelta | None
    last_refresh: datetime | None
    source: str
    detail: str


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _next_ist_cutoff(after: datetime, hour: int, minute: int) -> datetime:
    """First occurrence of hour:minute IST strictly after ``after``."""
    a = after.astimezone(IST)
    cutoff = a.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if cutoff <= a:
        cutoff += timedelta(days=1)
    return cutoff.astimezone(timezone.utc)


def _next_ist_midnight(after: datetime) -> datetime:
    return _next_ist_cutoff(after, 0, 0)


def compute_expires_at(spec: TokenSpec, issued_at: datetime) -> datetime:
    """Absolute wall-clock expiry per broker rule (never issued_at + ttl naively)."""
    if spec.expiry_kind is ExpiryKind.FIXED_IST_CUTOFF:
        return _next_ist_cutoff(issued_at, spec.cutoff_hour, spec.cutoff_minute)
    if spec.expiry_kind is ExpiryKind.DAILY_MIDNIGHT:
        return _next_ist_midnight(issued_at)
    if spec.expiry_kind in (ExpiryKind.ROLLING_TTL, ExpiryKind.LONG_TTL):
        return issued_at + (spec.ttl or timedelta(hours=24))
    return issued_at + timedelta(hours=24)


def _parse(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def compute_status(
    spec: TokenSpec,
    *,
    now: datetime | None = None,
    locked_out: bool = False,
) -> TokenStatus:
    now = now or now_utc()

    if locked_out:
        return TokenStatus(
            broker=spec.broker, tier=spec.tier, code=StatusCode.LOCKED_OUT,
            has_token=False, issued_at=None, expires_at=None, expires_in=None,
            last_refresh=None, source="", detail="circuit breaker open — awaiting human reset",
        )

    if not secrets.has_all(spec.reads_secrets):
        return TokenStatus(
            broker=spec.broker, tier=spec.tier, code=StatusCode.MISSING_INPUTS,
            has_token=False, issued_at=None, expires_at=None, expires_in=None,
            last_refresh=None, source="", detail="required credentials not present",
        )

    # Self-auth brokers hold nothing on disk; the adapter re-logs in on connect.
    if spec.is_self_auth:
        exp = _next_ist_midnight(now)
        return TokenStatus(
            broker=spec.broker, tier=spec.tier, code=StatusCode.SELF_AUTH,
            has_token=False, issued_at=None, expires_at=exp, expires_in=exp - now,
            last_refresh=None, source="self-auth", detail="re-auth on connect (TOTP/SID)",
        )

    # File-token brokers.
    token = secrets.read_token(spec.token_secret or "")
    if token is None:
        return TokenStatus(
            broker=spec.broker, tier=spec.tier, code=StatusCode.MISSING,
            has_token=False, issued_at=None, expires_at=None, expires_in=None,
            last_refresh=None, source="", detail="no token on disk — bootstrap/paste required",
        )

    meta = secrets.read_meta(spec.token_secret or "")
    if not meta or meta.get("fingerprint") != secrets.fingerprint(token):
        # Token present but unsigned or hand-pasted without meta → don't trust.
        return TokenStatus(
            broker=spec.broker, tier=spec.tier, code=StatusCode.UNVERIFIED,
            has_token=True, issued_at=None, expires_at=None, expires_in=None,
            last_refresh=None, source=(meta or {}).get("source", "manual"),
            detail="token present but meta missing/mismatched — refresh to verify",
        )

    issued_at = _parse(meta.get("issued_at")) or now
    expires_at = _parse(meta.get("expires_at")) or compute_expires_at(spec, issued_at)
    expires_in = expires_at - now

    if expires_in <= timedelta(0):
        code = StatusCode.EXPIRED
    elif expires_in <= spec.warn_before:
        code = StatusCode.WARN
    else:
        code = StatusCode.OK

    return TokenStatus(
        broker=spec.broker, tier=spec.tier, code=code,
        has_token=True, issued_at=issued_at, expires_at=expires_at, expires_in=expires_in,
        last_refresh=issued_at, source=meta.get("source", "jugaad"),
        detail=spec.note,
    )


def humanize(td: timedelta | None) -> str:
    if td is None:
        return "—"
    secs = int(td.total_seconds())
    if secs <= 0:
        return "EXPIRED"
    days, rem = divmod(secs, 86400)
    hours, rem = divmod(rem, 3600)
    mins = rem // 60
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {mins}m"
    return f"{mins}m"
