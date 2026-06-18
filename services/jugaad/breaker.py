"""
breaker — per-broker circuit breaker so a refresh bug can't lock you out of all
seven brokers at once (the 7-broker failover becoming a 7-broker SPOF).

Rules:
  * Bounded backoff: attempt, then 30s / 2m / 8m, then OPEN.
  * Credential-class failures (invalid TOTP / bad password) are NEVER retried —
    they will not self-heal and every attempt burns the broker's lockout budget.
    One such failure opens the breaker immediately.
  * The failure count is PERSISTED (sidecar JSON in the tokens dir) so a crash-loop
    can't silently reset the counter and defeat the breaker.

State is keyed per broker. The manager consults `allow()` before any attempt and
calls `record_success()` / `record_failure()` after.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from . import secrets

log = logging.getLogger(__name__)

# Backoff after the Nth consecutive transient failure (index = failures-1).
_BACKOFF = (timedelta(seconds=30), timedelta(minutes=2), timedelta(minutes=8))
_MAX_TRANSIENT = len(_BACKOFF)  # after this many, open the breaker
_STATE_SUFFIX = ".breaker.json"


@dataclass
class BreakerRecord:
    broker: str
    consecutive_failures: int = 0
    open: bool = False
    next_attempt_at: datetime | None = None
    last_error: str = ""

    def to_dict(self) -> dict:
        return {
            "broker": self.broker,
            "consecutive_failures": self.consecutive_failures,
            "open": self.open,
            "next_attempt_at": self.next_attempt_at.isoformat() if self.next_attempt_at else None,
            "last_error": self.last_error,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "BreakerRecord":
        nxt = d.get("next_attempt_at")
        return cls(
            broker=d.get("broker", "?"),
            consecutive_failures=int(d.get("consecutive_failures", 0)),
            open=bool(d.get("open", False)),
            next_attempt_at=datetime.fromisoformat(nxt) if nxt else None,
            last_error=d.get("last_error", ""),
        )


def _state_name(broker: str) -> str:
    return f"{broker}{_STATE_SUFFIX}"


@dataclass
class CircuitBreaker:
    """In-memory breaker with persistence to the tokens dir."""

    _records: dict[str, BreakerRecord] = field(default_factory=dict)

    def _load(self, broker: str) -> BreakerRecord:
        if broker in self._records:
            return self._records[broker]
        raw = secrets.read_token(_state_name(broker))
        if raw:
            try:
                rec = BreakerRecord.from_dict(json.loads(raw))
            except (json.JSONDecodeError, ValueError):
                rec = BreakerRecord(broker=broker)
        else:
            rec = BreakerRecord(broker=broker)
        self._records[broker] = rec
        return rec

    def _persist(self, rec: BreakerRecord) -> None:
        try:
            secrets.write_blob(_state_name(rec.broker), json.dumps(rec.to_dict()))
        except Exception:  # persistence is best-effort; never block a refresh
            log.warning("jugaad: could not persist breaker state for %s", rec.broker)

    def is_open(self, broker: str) -> bool:
        return self._load(broker).open

    def allow(self, broker: str, now: datetime | None = None) -> bool:
        """True if an attempt is permitted right now."""
        now = now or datetime.now(timezone.utc)
        rec = self._load(broker)
        if rec.open:
            return False
        if rec.next_attempt_at and now < rec.next_attempt_at:
            return False
        return True

    def record_success(self, broker: str) -> None:
        rec = self._load(broker)
        rec.consecutive_failures = 0
        rec.open = False
        rec.next_attempt_at = None
        rec.last_error = ""
        self._persist(rec)

    def record_failure(
        self,
        broker: str,
        *,
        credential_error: bool,
        error: str = "",
        now: datetime | None = None,
    ) -> BreakerRecord:
        now = now or datetime.now(timezone.utc)
        rec = self._load(broker)
        rec.consecutive_failures += 1
        rec.last_error = error  # caller must pass an already-redacted string
        if credential_error or rec.consecutive_failures >= _MAX_TRANSIENT:
            rec.open = True
            rec.next_attempt_at = None
        else:
            backoff = _BACKOFF[min(rec.consecutive_failures - 1, len(_BACKOFF) - 1)]
            rec.next_attempt_at = now + backoff
        self._persist(rec)
        return rec

    def reset(self, broker: str) -> None:
        """Manual human reset of an open breaker."""
        rec = BreakerRecord(broker=broker)
        self._records[broker] = rec
        self._persist(rec)
