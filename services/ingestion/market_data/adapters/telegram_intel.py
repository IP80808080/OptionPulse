"""
TelegramIntelAdapter — public Telegram channel monitor.

Monitors public F&O-related Telegram channels for ticker mentions and
operator patterns. Never joins private groups. Stores in ClickHouse.
Emits OPERATOR_PATTERN alerts to Redpanda flow.events when matched.
"""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path

try:
    from telethon import TelegramClient, events  # type: ignore[import]
except ImportError:
    TelegramClient = None  # type: ignore[assignment,misc]
    events = None  # type: ignore[assignment]

try:
    from aiokafka import AIOKafkaProducer  # type: ignore[import]
except ImportError:
    AIOKafkaProducer = None  # type: ignore[assignment,misc]

log = logging.getLogger(__name__)

REDPANDA_BROKERS = os.getenv("REDPANDA_BROKERS", "localhost:9092")
VALKEY_URL = os.getenv("VALKEY_URL", "redis://localhost:6379")

PUBLIC_CHANNELS = [
    "NSEBSEUpdates",
    "IndiaStocksNews",
    "nifty_options_flow",
    "optionstradingIndia",
    "dalal_street_analysis",
]

OPERATOR_PATTERN_REGEX = re.compile(
    r"(?i)(buy now|target \d+|breakout|urgent|must buy|100% return)"
)

TICKER_REGEX = re.compile(
    r"\b("
    r"RELIANCE|TCS|HDFC(?:BANK)?|INFY|ICICI(?:BANK)?|SBIN|BAJFINANCE"
    r"|HINDUNILVR|ITC|KOTAKBANK|LT|ASIANPAINT|AXISBANK|MARUTI|SUNPHARMA"
    r"|TITAN|WIPRO|NTPC|POWERGRID|ULTRACEMCO|NIFTY|BANKNIFTY"
    r")\b"
)


class TelegramIntelAdapter:
    """Telethon-based public Telegram channel monitor for Indian F&O intelligence."""

    def __init__(
        self,
        api_id_path: str = "/run/secrets/telegram_api_id",
        api_hash_path: str = "/run/secrets/telegram_api_hash",
        session_path: str = "/data/telegram_session",
    ) -> None:
        self.api_id_path = Path(api_id_path)
        self.api_hash_path = Path(api_hash_path)
        self.session_path = session_path
        self._client: object | None = None
        self._producer: object | None = None

    async def start(self) -> None:
        if AIOKafkaProducer:
            self._producer = AIOKafkaProducer(bootstrap_servers=REDPANDA_BROKERS)
            await self._producer.start()  # type: ignore[union-attr]

        if not TelegramClient:
            log.warning("telethon not installed — TelegramIntelAdapter disabled")
            return

        api_id = int(self.api_id_path.read_text().strip())
        api_hash = self.api_hash_path.read_text().strip()

        self._client = TelegramClient(self.session_path, api_id, api_hash)
        await self._client.start()  # type: ignore[union-attr]

        @self._client.on(events.NewMessage(chats=PUBLIC_CHANNELS))  # type: ignore[union-attr]
        async def handler(event: object) -> None:
            await self.on_new_message(event)

        log.info("telegram: monitoring %d public channels", len(PUBLIC_CHANNELS))
        await self._client.run_until_disconnected()  # type: ignore[union-attr]

    async def on_new_message(self, event: object) -> None:
        try:
            text = event.message.text or ""  # type: ignore[union-attr]
            channel = getattr(getattr(event, "chat", None), "username", "unknown")

            tickers = TICKER_REGEX.findall(text.upper())
            is_operator_pattern = bool(OPERATOR_PATTERN_REGEX.search(text))

            if not tickers and not is_operator_pattern:
                return

            mention = {
                "channel": channel,
                "message_id": getattr(event, "id", 0),
                "text": text[:500],
                "tickers": tickers,
                "is_operator_pattern": is_operator_pattern,
                "ts": str(getattr(event, "date", "")),
            }

            log.debug("telegram mention: %s tickers=%s operator=%s", channel, tickers, is_operator_pattern)

            if is_operator_pattern and tickers and self._producer:
                import json

                payload = json.dumps(
                    {
                        "event_type": "OPERATOR_PATTERN",
                        "source": "telegram",
                        **mention,
                    }
                ).encode()
                await self._producer.send(  # type: ignore[union-attr]
                    "flow.events", value=payload, key=channel.encode()
                )
        except Exception as exc:
            log.error("telegram on_new_message error: %s", exc)
