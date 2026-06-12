"""
FounderTelegramBot — personal Telegram bot for founder-tier signal delivery.

Sends rich Markdown messages with inline keyboard actions (Details / Noted / Mute 1h).
Callback handler marks signals read in Postgres and sets Valkey mute keys.
Credentials loaded from /run/secrets/ only (B-SEC-1).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .router import FounderAlertRouter

log = logging.getLogger(__name__)


def _read_secret(path: str) -> str:
    return Path(path).read_text().strip()


class FounderTelegramBot:
    def __init__(
        self,
        bot_token_path: str = "/run/secrets/telegram_bot_token",
        founder_chat_id_path: str = "/run/secrets/telegram_founder_chat_id",
        valkey=None,
        pg_conn=None,
    ) -> None:
        self._bot_token_path = bot_token_path
        self._founder_chat_id_path = founder_chat_id_path
        self._valkey = valkey
        self._pg_conn = pg_conn
        self._bot = None

    def _get_bot(self):
        if self._bot is None:
            from telegram import Bot  # type: ignore[import]
            token = _read_secret(self._bot_token_path)
            self._bot = Bot(token=token)
        return self._bot

    def _chat_id(self) -> str:
        return _read_secret(self._founder_chat_id_path)

    async def send_signal(self, event: dict, router: "FounderAlertRouter") -> None:
        from telegram import (  # type: ignore[import]
            InlineKeyboardButton,
            InlineKeyboardMarkup,
        )

        message = router.format_rich(event)
        event_id = event.get("event_id", "")
        signal_type = event.get("signal_type", "")
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("📊 Details", callback_data=f"detail:{event_id}"),
                InlineKeyboardButton("✅ Noted",   callback_data=f"noted:{event_id}"),
                InlineKeyboardButton("🔕 Mute 1h", callback_data=f"mute:{signal_type}:3600"),
            ]
        ])
        try:
            bot = self._get_bot()
            chat_id = self._chat_id()
            await bot.send_message(
                chat_id=chat_id,
                text=message,
                parse_mode="Markdown",
                reply_markup=keyboard,
            )
            log.debug("telegram signal sent event_id=%s", event_id)
        except Exception:
            log.exception("telegram send_signal failed event_id=%s", event_id)

    async def handle_callback(self, update, context) -> None:
        data: str = update.callback_query.data

        if data.startswith("noted:"):
            event_id = data.split(":", 1)[1]
            self._mark_read(event_id)

        elif data.startswith("mute:"):
            parts = data.split(":")
            signal_type = parts[1]
            ttl = int(parts[2]) if len(parts) > 2 else 3600
            if self._valkey:
                self._valkey.set(f"mute:{signal_type}", "1", ex=ttl)
                log.info("muted signal_type=%s for %ds", signal_type, ttl)

        elif data.startswith("detail:"):
            event_id = data.split(":", 1)[1]
            await self._send_details(event_id, update)

        await update.callback_query.answer()

    def check_muted(self, signal_type: str) -> bool:
        if not self._valkey:
            return False
        return bool(self._valkey.exists(f"mute:{signal_type}"))

    def _mark_read(self, event_id: str) -> None:
        if not self._pg_conn:
            return
        try:
            with self._pg_conn.cursor() as cur:
                cur.execute(
                    "UPDATE founder_alerts SET read_at = NOW() WHERE signal_id = %s",
                    (event_id,),
                )
            self._pg_conn.commit()
        except Exception:
            log.exception("mark_read failed event_id=%s", event_id)

    async def _send_details(self, event_id: str, update) -> None:
        await update.callback_query.message.reply_text(
            f"📋 Event `{event_id}` — detailed context fetch not yet implemented.",
            parse_mode="Markdown",
        )
