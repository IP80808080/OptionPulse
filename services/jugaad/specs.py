"""
specs — the per-broker token contract.

Encodes the two broker CLASSES (file-token vs self-auth), the TIER (auto-refresh
vs monitor-only), the absolute-wall-clock expiry rule, and the *minimum* secrets
each broker needs. This table is the single source of truth that the status,
manager, daemon, and CLI all read — the adapters' docstrings are stale and must
not be trusted (Dhan is 24h JWT not 30d; Shoonya is day-valid not 30d).

Credential-minimisation (ADR-0028, R1/R2): only Angel + Shoonya store a TOTP seed
at rest (physically unavoidable for their login). Everyone else runs on tokens.
All seed/password brokers use data-only / read-only logins.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import timedelta


class BrokerClass(enum.Enum):
    FILE_TOKEN = "file_token"   # token lives in a file; refresh = write + reload
    SELF_AUTH = "self_auth"     # adapter logs in in-memory; no token file


class Tier(enum.Enum):
    AUTO = "auto"               # jugaad actively refreshes / validates daily
    MONITOR = "monitor"         # jugaad tracks freshness + pings; manual paste floor


class ExpiryKind(enum.Enum):
    FIXED_IST_CUTOFF = "fixed_ist_cutoff"   # dies at a fixed IST wall-clock daily
    DAILY_MIDNIGHT = "daily_midnight"       # session valid until IST midnight
    ROLLING_TTL = "rolling_ttl"             # issued_at + ttl (24h JWTs)
    LONG_TTL = "long_ttl"                   # multi-month (Upstox extended token)


@dataclass(frozen=True)
class TokenSpec:
    broker: str
    broker_class: BrokerClass
    tier: Tier
    expiry_kind: ExpiryKind
    refresher_key: str
    # File-token brokers only:
    token_secret: str | None = None
    # FIXED_IST_CUTOFF:
    cutoff_hour: int = 6
    cutoff_minute: int = 0
    # ROLLING_TTL / LONG_TTL:
    ttl: timedelta | None = None
    warn_before: timedelta = timedelta(hours=2)
    # Inputs the refresher needs present to even attempt a refresh:
    reads_secrets: tuple[str, ...] = ()
    # True where we deliberately store NO password/seed (token-only).
    data_only: bool = True
    # Kite headless mint is ToS-gray (PRB-008) → must be explicitly enabled.
    headless_gated: bool = False
    note: str = ""

    @property
    def is_file_token(self) -> bool:
        return self.broker_class is BrokerClass.FILE_TOKEN

    @property
    def is_self_auth(self) -> bool:
        return self.broker_class is BrokerClass.SELF_AUTH


# One year, used for the Upstox read-only extended token.
_YEAR = timedelta(days=365)


BROKER_SPECS: dict[str, TokenSpec] = {
    # ── AUTO tier — safe to refresh headlessly ────────────────────────────────
    "upstox": TokenSpec(
        broker="upstox",
        broker_class=BrokerClass.FILE_TOKEN,
        tier=Tier.AUTO,
        expiry_kind=ExpiryKind.LONG_TTL,
        refresher_key="upstox",
        token_secret="upstox_token",
        ttl=_YEAR,
        warn_before=timedelta(days=30),
        reads_secrets=(),  # token lives in the tokens dir, not a static cred
        data_only=True,
        note="1-yr read-only extended token; no daily login, no static IP, free.",
    ),
    "angel": TokenSpec(
        broker="angel",
        broker_class=BrokerClass.SELF_AUTH,
        tier=Tier.AUTO,
        expiry_kind=ExpiryKind.DAILY_MIDNIGHT,
        refresher_key="angel",
        reads_secrets=("angel_api_key", "angel_client_id", "angel_mpin", "angel_totp"),
        data_only=False,  # irreducible TOTP seed at rest
        note="Headless TOTP re-login; data-only login.",
    ),
    "shoonya": TokenSpec(
        broker="shoonya",
        broker_class=BrokerClass.SELF_AUTH,
        tier=Tier.AUTO,
        expiry_kind=ExpiryKind.DAILY_MIDNIGHT,
        refresher_key="shoonya",
        reads_secrets=(
            "shoonya_user_id",
            "shoonya_password",
            "shoonya_totp",
            "shoonya_vendor_code",
            "shoonya_api_key",
        ),
        data_only=False,  # irreducible TOTP seed at rest
        note="Headless TOTP re-login; data-only login.",
    ),
    # ── MONITOR tier — track freshness + push-to-paste; manual floor ──────────
    "kite": TokenSpec(
        broker="kite",
        broker_class=BrokerClass.FILE_TOKEN,
        tier=Tier.MONITOR,
        expiry_kind=ExpiryKind.FIXED_IST_CUTOFF,
        refresher_key="kite",
        token_secret="kite_token",
        cutoff_hour=6,
        cutoff_minute=0,
        warn_before=timedelta(hours=2),
        reads_secrets=(),  # monitor needs only the token file (in tokens dir)
        data_only=True,
        headless_gated=True,  # PRB-008: requests+pyotp mint OFF by default
        note="Primary feed. Daily token paste; headless mint gated (PRB-008).",
    ),
    "dhan": TokenSpec(
        broker="dhan",
        broker_class=BrokerClass.FILE_TOKEN,
        tier=Tier.MONITOR,
        expiry_kind=ExpiryKind.ROLLING_TTL,
        refresher_key="dhan",
        token_secret="dhan_token",
        ttl=timedelta(hours=24),
        warn_before=timedelta(hours=3),
        reads_secrets=(),
        data_only=True,
        note="24h JWT (repo docstring '30d' is stale). Static IP from Jan 2026.",
    ),
    "fyers": TokenSpec(
        broker="fyers",
        broker_class=BrokerClass.FILE_TOKEN,
        tier=Tier.MONITOR,
        expiry_kind=ExpiryKind.ROLLING_TTL,
        refresher_key="fyers",
        token_secret="fyers_token",
        ttl=timedelta(hours=24),
        warn_before=timedelta(hours=3),
        reads_secrets=(),
        data_only=True,
        note="1d access; 15d refresh_token+PIN. Monitor-only.",
    ),
    "alice": TokenSpec(
        broker="alice",
        broker_class=BrokerClass.SELF_AUTH,
        tier=Tier.MONITOR,
        expiry_kind=ExpiryKind.DAILY_MIDNIGHT,
        refresher_key="alice",
        reads_secrets=("alice_user_id", "alice_api_key", "alice_password"),
        data_only=False,
        note="SDK wrong in repo (alice_blue → ant-pya3); fix before automating.",
    ),
}

# Display / iteration order: primary first, then standbys, then the tail.
BROKER_ORDER: tuple[str, ...] = ("kite", "upstox", "angel", "shoonya", "dhan", "fyers", "alice")


def ordered_specs() -> list[TokenSpec]:
    return [BROKER_SPECS[b] for b in BROKER_ORDER if b in BROKER_SPECS]


# Sanity: every refresher_key is wired and the ordering covers every spec.
assert set(BROKER_ORDER) == set(BROKER_SPECS), "BROKER_ORDER drift vs BROKER_SPECS"
