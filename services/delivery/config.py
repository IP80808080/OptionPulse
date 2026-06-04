"""
DeliveryConfig — delivery service settings loaded from environment.

DELIVERY_FILTERS_JSON accepts a JSON array of AlertFilter dicts so a
single env var can define multiple named filters without a database.
Full per-user filter persistence arrives in S3.2 (Stripe + gating).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from .models import AlertFilter

_DEFAULT_FILTER = {
    "filter_id": "default",
    "label": "All flow ≥ $100k",
    "tickers": [],
    "classifications": ["sweep", "block"],
    "sides": [],
    "min_premium_usd": 100000.0,
    "zero_dte_only": False,
    "discord_webhook_url": "",
    "telegram_chat_id": "",
}


@dataclass
class DeliveryConfig:
    brokers: str
    enriched_topic: str
    group_id: str
    filters: list[AlertFilter] = field(default_factory=list)

    # Global channel credentials (fallback when a filter has no per-filter creds)
    discord_webhook_url: str = ""
    telegram_bot_token: str = ""

    @classmethod
    def from_env(cls) -> "DeliveryConfig":
        raw = os.environ.get("DELIVERY_FILTERS_JSON", "")
        if raw:
            filter_dicts = json.loads(raw)
        else:
            # Single-filter shorthand via individual env vars
            single = dict(_DEFAULT_FILTER)
            single["discord_webhook_url"] = os.environ.get("DISCORD_WEBHOOK_URL", "")
            single["telegram_chat_id"] = os.environ.get("TELEGRAM_CHAT_ID", "")
            single["min_premium_usd"] = float(
                os.environ.get("DEFAULT_MIN_PREMIUM_USD", "100000")
            )
            filter_dicts = [single]

        return cls(
            brokers=os.environ.get("REDPANDA_BROKERS", "localhost:9092"),
            enriched_topic=os.environ.get("ENRICHED_TOPIC", "flow.enriched"),
            group_id=os.environ.get("DELIVERY_GROUP_ID", "delivery-service"),
            filters=[AlertFilter.from_dict(d) for d in filter_dicts],
            discord_webhook_url=os.environ.get("DISCORD_WEBHOOK_URL", ""),
            telegram_bot_token=os.environ.get("TELEGRAM_BOT_TOKEN", ""),
        )
