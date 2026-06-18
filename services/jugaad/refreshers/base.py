"""
refreshers.base — the contract every broker refresher implements.

A refresher knows ONE broker's auth flow. It must:
  * never raise — return a RefreshResult(ok=False, ...) instead (a thrown
    refresher would starve the other brokers, S2-A);
  * never put secret material in `detail` (it is logged/alerted/ops-logged) —
    only class-name + safe message + fingerprint;
  * classify failures so the breaker knows what to do: CredentialError =
    never-retry (opens the breaker); TransientError = backoff-and-retry.

File-token refreshers that MINT a token write it themselves via secrets.write_token
(so the atomic write + signed meta happen in one place) and return rotated=True.
Self-auth refreshers don't write a file — they validate a login and return
rotated=False; the manager publishes a reauth signal so the live adapter re-logs in.
"""

from __future__ import annotations

import abc
from typing import NamedTuple

from ..specs import TokenSpec


class RefreshError(Exception):
    """Base for refresher failures."""


class CredentialError(RefreshError):
    """Bad password / invalid TOTP / revoked key — will NOT self-heal. Never retry."""


class TransientError(RefreshError):
    """Network / rate-limit / temporary — safe to back off and retry."""


class RefreshResult(NamedTuple):
    ok: bool
    detail: str            # safe, redactable; never raw secret material
    rotated: bool          # True if a new token file was written
    fingerprint: str = ""  # sha256(token)[:12] when rotated, else ""

    @classmethod
    def sdk_absent(cls, broker: str) -> "RefreshResult":
        return cls(False, f"{broker}: sdk-absent (package not installed)", False)

    @classmethod
    def disabled(cls, msg: str) -> "RefreshResult":
        return cls(False, msg, False)


class BaseRefresher(abc.ABC):
    """One broker's refresh/validate logic."""

    def __init__(self, spec: TokenSpec) -> None:
        self.spec = spec

    @property
    def broker(self) -> str:
        return self.spec.broker

    @abc.abstractmethod
    async def refresh(self) -> RefreshResult:
        """Mint/validate the token. Must not raise; classify via RefreshResult."""

    async def validate(self) -> RefreshResult:
        """Confirm the current credential still works. Defaults to refresh()."""
        return await self.refresh()
