"""
TelegramChannelManager — public funnel channel + paid subscriber channel.

Two channels:
  • PUBLIC (free-trial funnel): at most one teaser/day (EXPIRY_SETUP or a top-1
    signal with confidence > 75), 3 lines, no narrative, with an upgrade link.
  • PAID (subscriber channel): the bot mints single-use 24h invite links on an
    *active* subscription, soft-removes members when a subscription lapses, and
    posts filtered real-time alerts.

Compliance (verified by boundary-guardian for P3.3):
  • B-CMP-3: a paid invite is minted only after a DB check confirms the user has an
    active subscription — never trusted from a caller/webhook payload.
  • B-DATA-1: both the paid post and the public teaser apply the shared
    PAID_CLEARED_SOURCES allowlist (imported from the paid emailer, not duplicated) —
    signals sourced from nse_hidden/shoonya/alice/bse stay blocked until PRB-002/004/
    005/006 close. Default-deny on unknown source.
  • B-AI-1: the paid post truncates the narrative to 120 chars FIRST and runs the
    *posted* string through the advice-filter; the public teaser carries no narrative.
  • B-SEC-1: bot token + channel IDs from /run/secrets/ only.

python-telegram-bot is imported lazily (absent from the delivery CI image); a bot
object can be injected for tests. The invite link is cached in Valkey (24h TTL,
matching the link expiry) rather than a Postgres column (none exists in the
subscriptions schema; an ephemeral link is a natural Valkey fit).
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

from services.delivery.email.paid_alert_emailer import PAID_CLEARED_SOURCES
from services.enrichment.advice_filter import FILTER

from .signal_emojis import emoji_for

log = logging.getLogger(__name__)

PUBLIC_POSTED_KEY = "public:channel:posted_today"
PUBLIC_CONFIDENCE_FLOOR = 75.0
UPGRADE_URL = "https://optionpulse.in/upgrade"
INVITE_TTL_SECONDS = 86400  # 24h
NARRATIVE_MAX = 120


def _read_secret(path: str) -> str:
    return Path(path).read_text().strip()


class TelegramChannelManager:
    def __init__(
        self,
        bot_token_path: str = "/run/secrets/telegram_bot_token",
        public_channel_id_path: str = "/run/secrets/telegram_public_channel_id",
        paid_channel_id_path: str = "/run/secrets/telegram_paid_channel_id",
        valkey=None,
        pg_conn=None,
        bot=None,
    ) -> None:
        self._bot_token_path = bot_token_path
        self._public_channel_id_path = public_channel_id_path
        self._paid_channel_id_path = paid_channel_id_path
        self._valkey = valkey
        self._pg = pg_conn
        self._bot = bot

    def _get_bot(self):
        if self._bot is None:
            from telegram import Bot  # type: ignore[import]

            self._bot = Bot(token=_read_secret(self._bot_token_path))
        return self._bot

    def _public_id(self) -> str:
        return _read_secret(self._public_channel_id_path)

    def _paid_id(self) -> str:
        return _read_secret(self._paid_channel_id_path)

    @staticmethod
    def _source_cleared(event: dict) -> bool:
        """B-DATA-1: only ToS-cleared sources may reach subscribers."""
        return event.get("source", "") in PAID_CLEARED_SOURCES

    # ── public funnel channel ──────────────────────────────────────────────────

    async def post_to_public_channel(self, signal: dict) -> bool:
        """Post at most one teaser/day. Returns True if a message was sent."""
        signal_type = signal.get("signal_type", "")
        confidence = signal.get("confidence") or 0
        # eligibility: EXPIRY_SETUP teaser or a strong top-1 signal
        if signal_type != "EXPIRY_SETUP" and confidence <= PUBLIC_CONFIDENCE_FLOOR:
            return False
        # B-DATA-1: the teaser source must be ToS-cleared too
        if not self._source_cleared(signal):
            log.info("public teaser blocked: source=%s not cleared", signal.get("source", ""))
            return False
        # once per day
        if self._valkey is not None and self._valkey.get(PUBLIC_POSTED_KEY):
            return False

        await self._get_bot().send_message(
            chat_id=self._public_id(),
            text=self.format_public_message(signal),
            parse_mode="Markdown",
        )
        if self._valkey is not None:
            self._valkey.set(PUBLIC_POSTED_KEY, "1", ex=INVITE_TTL_SECONDS)
        return True

    def format_public_message(self, signal: dict) -> str:
        """Exactly 3 lines: teaser + curiosity gap + upgrade link. No narrative."""
        emoji = emoji_for(signal.get("signal_type", ""))
        confidence = signal.get("confidence") or 0
        line1 = f"{emoji} {signal.get('symbol', '')} — {signal.get('signal_type', '')} (confidence {confidence:.0f})"
        line2 = "Full context available for paid subscribers."
        line3 = f"[Get real-time alerts →]({UPGRADE_URL})"
        return "\n".join([line1, line2, line3])

    # ── paid channel access control ────────────────────────────────────────────

    async def add_subscriber_to_paid_channel(self, user_email: str) -> str | None:
        """Mint a single-use 24h invite — only for an active paid subscription (B-CMP-3)."""
        if not self._has_active_subscription(user_email):
            log.warning("paid invite denied: no active subscription email=%s", user_email)
            return None
        link = await self._get_bot().create_chat_invite_link(
            chat_id=self._paid_id(),
            member_limit=1,
            expire_date=int(time.time()) + INVITE_TTL_SECONDS,
        )
        invite_url = getattr(link, "invite_link", link)
        if self._valkey is not None:
            self._valkey.set(f"telegram:invite:{user_email}", invite_url, ex=INVITE_TTL_SECONDS)
        return invite_url

    async def remove_subscriber_from_paid_channel(self, telegram_user_id: int) -> None:
        """Soft-remove on a lapsed subscription.

        ban + immediate unban kicks the member WITHOUT a permanent ban, so a user who
        later resubscribes can be re-invited. Do NOT drop the unban step — that would
        permanently lock out anyone who ever lapses. (Telegram's admin log will show a
        transient 'banned' entry; that is expected.)
        """
        bot = self._get_bot()
        paid_id = self._paid_id()
        await bot.ban_chat_member(chat_id=paid_id, user_id=telegram_user_id)
        await bot.unban_chat_member(chat_id=paid_id, user_id=telegram_user_id)

    async def post_to_paid_channel(self, signal: dict) -> bool:
        """Post a filtered real-time alert to the paid channel. Returns True if sent."""
        if not self._source_cleared(signal):
            log.info("paid post blocked: source=%s not cleared (B-DATA-1)", signal.get("source", ""))
            return False
        # BUG-16: filter the FULL untruncated narrative FIRST. Filtering only the assembled
        # (120-char-truncated) message could let a directive word past if it sat beyond the
        # cut, or be split across the truncation boundary. If the full narrative is clean,
        # any substring of it is clean too — so this is strictly stronger (B-AI-1).
        narrative = signal.get("narrative", "") or ""
        if narrative and not FILTER.is_safe(narrative):
            log.warning(
                "paid post suppressed (B-AI-1, full narrative) violations=%s",
                FILTER.which_banned(narrative),
            )
            return False
        message = self.format_paid_message(signal)
        if not FILTER.is_safe(message):  # B-AI-1 backstop: filter the exact string that ships
            log.warning("paid post suppressed (B-AI-1) violations=%s", FILTER.which_banned(message))
            return False
        await self._get_bot().send_message(
            chat_id=self._paid_id(), text=message, parse_mode="Markdown"
        )
        return True

    def format_paid_message(self, signal: dict) -> str:
        """3-line rich alert; narrative truncated to 120 chars before it is filtered/sent."""
        emoji = emoji_for(signal.get("signal_type", ""))
        confidence = signal.get("confidence") or 0
        line1 = f"{emoji} {signal.get('signal_type', '')} | {signal.get('symbol', '')} | Confidence: {confidence:.0f}"
        ctx = []
        if signal.get("oi_change") is not None:
            ctx.append(f"OI {signal['oi_change']:+,}")
        if signal.get("india_vix") is not None:
            ctx.append(f"VIX: {signal['india_vix']:.1f}")
        if signal.get("pcr") is not None:
            ctx.append(f"PCR: {signal['pcr']:.2f}")
        if signal.get("days_to_expiry") is not None:
            ctx.append(f"DTE: {signal['days_to_expiry']}d")
        line2 = " | ".join(ctx) or "-"
        line3 = (signal.get("narrative", "") or "")[:NARRATIVE_MAX]
        return "\n".join([line1, line2, line3])

    # ── helpers ────────────────────────────────────────────────────────────────

    def _has_active_subscription(self, user_email: str) -> bool:
        if self._pg is None:
            return False
        cur = self._pg.cursor()
        cur.execute(
            """
            SELECT 1 FROM users u
            JOIN subscriptions s ON s.user_id = u.id
            WHERE u.email = %s AND u.tier = 'paid' AND s.status = 'active'
            LIMIT 1
            """,
            (user_email,),
        )
        return cur.fetchone() is not None
