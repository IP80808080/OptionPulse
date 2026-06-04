"""
FanOut — broadcasts an AlertMatch to all configured channels.

Non-blocking: a failed channel send is logged and skipped; it never
stops delivery to other channels or halts the consumer loop.  This
mirrors the B-AI-2 pattern for narrative generation.

Channel routing:
  1. Each AlertFilter carries optional per-filter discord_webhook_url
     and telegram_chat_id overrides.
  2. If a per-filter override is absent, the global config creds are used.
  3. If the global creds are also absent, that channel is skipped silently.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from .channels.discord import DiscordChannel
from .channels.telegram import TelegramChannel
from .models import AlertFilter, AlertMatch

if TYPE_CHECKING:
    from .config import DeliveryConfig

log = logging.getLogger(__name__)


class FanOut:
    def __init__(self, cfg: "DeliveryConfig") -> None:
        self._cfg = cfg

    def _channels_for(self, f: AlertFilter):
        channels = []
        webhook = f.discord_webhook_url or self._cfg.discord_webhook_url
        if webhook:
            try:
                channels.append(DiscordChannel(webhook))
            except ValueError as exc:
                log.debug("discord skip  filter=%s  reason=%s", f.filter_id, exc)

        chat_id = f.telegram_chat_id
        if chat_id and self._cfg.telegram_bot_token:
            try:
                channels.append(TelegramChannel(self._cfg.telegram_bot_token, chat_id))
            except ValueError as exc:
                log.debug("telegram skip  filter=%s  reason=%s", f.filter_id, exc)

        return channels

    async def dispatch(self, matches: list[AlertMatch], filters_by_id: dict[str, AlertFilter]) -> None:
        tasks = []
        for match in matches:
            f = filters_by_id.get(match.filter_id)
            if f is None:
                continue
            for ch in self._channels_for(f):
                tasks.append(_send_safe(ch, match))

        if tasks:
            await asyncio.gather(*tasks)


async def _send_safe(channel, match: AlertMatch) -> None:
    try:
        await channel.send(match)
    except Exception as exc:
        log.warning("channel=%s send failed  filter=%s  err=%s", channel.name, match.filter_id, exc)
