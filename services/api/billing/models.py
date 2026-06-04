"""
Billing domain models.

SubscriberStatus — the OPRA-classification axis (nonpro / pro).
Tier            — the product-tier axis (free / retail / whale).
StatusAttestation — compliance record written to the append-only table.
CheckoutResult  — returned by StripeClient.create_checkout_session().
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class SubscriberStatus(str, Enum):
    FREE = "free"       # no active subscription
    NONPRO = "nonpro"   # retail investor — OPRA nonpro fees apply
    PRO = "pro"         # professional investor — OPRA pro fees (25× higher)


class Tier(str, Enum):
    FREE = "free"
    RETAIL = "retail"   # maps to SubscriberStatus.NONPRO for OPRA reconciliation
    WHALE = "whale"     # maps to SubscriberStatus.PRO  (S5.2 API access)


# OPRA classification for each billable tier (25× fee gap — ADR-0003, B-CMP-3)
TIER_OPRA_STATUS: dict[Tier, SubscriberStatus] = {
    Tier.FREE: SubscriberStatus.FREE,
    Tier.RETAIL: SubscriberStatus.NONPRO,
    Tier.WHALE: SubscriberStatus.PRO,
}


@dataclass
class StatusAttestation:
    user_id: str
    status: SubscriberStatus
    source: str                         # 'signup' | 'stripe_webhook' | 'admin'
    stripe_customer_id: str = ""
    metadata: dict = field(default_factory=dict)


@dataclass
class CheckoutResult:
    checkout_url: str
    session_id: str
    tier: Tier
