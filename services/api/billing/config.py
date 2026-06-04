"""
BillingConfig — billing service settings from environment.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class BillingConfig:
    stripe_secret_key: str
    stripe_webhook_secret: str
    stripe_retail_price_id: str   # Stripe Price ID for Retail (nonpro) tier
    stripe_whale_price_id: str    # Stripe Price ID for Whale (pro) tier
    postgres_dsn: str

    @classmethod
    def from_env(cls) -> "BillingConfig":
        return cls(
            stripe_secret_key=os.environ.get("STRIPE_SECRET_KEY", ""),
            stripe_webhook_secret=os.environ.get("STRIPE_WEBHOOK_SECRET", ""),
            stripe_retail_price_id=os.environ.get("STRIPE_RETAIL_PRICE_ID", ""),
            stripe_whale_price_id=os.environ.get("STRIPE_WHALE_PRICE_ID", ""),
            postgres_dsn=os.environ.get(
                "DATABASE_URL",
                "postgresql://optionpulse:change_me@localhost:5432/optionpulse",
            ),
        )
