"""
TelegramChannel — delivers alerts as Telegram bot messages (MarkdownV2).

Requires TELEGRAM_BOT_TOKEN env var and a per-filter telegram_chat_id.
Formatting is plain-text first (safe), with MarkdownV2 bold for key values.
B-AI-1 compliance: narrative reproduced verbatim from the enrichment stage.
"""

from __future__ import annotations

import json
import logging
import re
import urllib.request
from urllib.error import URLError

from ..models import AlertMatch
from .base import Channel

log = logging.getLogger(__name__)

_ESCAPE_RE = re.compile(r"([_*\[\]()~`>#+\-=|{}.!\\])")


def _esc(text: str) -> str:
    return _ESCAPE_RE.sub(r"\\\1", str(text))


def _format_premium(usd: float) -> str:
    if usd >= 1_000_000:
        return f"${usd / 1_000_000:.1f}M"
    if usd >= 1_000:
        return f"${usd / 1_000:.0f}k"
    return f"${usd:.0f}"


def _build_text(match: AlertMatch) -> str:
    ev = match.event
    cls_ = ev.get("classification", "single")
    side = ev.get("side", "mid")
    right = ev.get("right", "").upper()
    ticker = ev.get("underlying", "")
    premium = ev.get("premium_usd", 0.0)
    contracts = ev.get("contracts", 0)
    strike = ev.get("strike", 0.0)
    expiry = ev.get("expiry", "")
    iv_pct = ev.get("iv_percentile", 0.0)
    dte = ev.get("days_to_earnings")
    f4b = ev.get("form4_buys_30d", 0)
    f4s = ev.get("form4_sells_30d", 0)
    narrative = ev.get("narrative", "")
    is_sim = ev.get("is_simulated", False)

    emoji = {"sweep": "🌊", "block": "🧱", "single": "📌"}.get(cls_, "🔔")
    side_emoji = {"bid": "🔴", "ask": "🟢", "mid": "⚪"}.get(side, "⚪")

    lines = [
        f"{emoji} *{_esc(ticker)}* — *{_esc(_format_premium(premium))}* {_esc(cls_.upper())}",
        f"{side_emoji} {_esc(contracts):,} contracts · {_esc(right)} \\${_esc(f'{strike:.0f}')} · exp {_esc(expiry)}",
        f"IV {_esc(f'{iv_pct:.0f}')}th pct"
        + (f" · earnings in {_esc(str(dte))}d" if dte is not None else "")
        + (f" · {_esc(str(f4b))} insider buys/{_esc(str(f4s))} sells \\(30d\\)" if (f4b or f4s) else ""),
    ]
    if narrative:
        lines.append(f"_{_esc(narrative)}_")
    if is_sim:
        lines.append("_\\(simulated data\\)_")
    lines.append(f"filter: {_esc(match.label)}")
    return "\n".join(lines)


class TelegramChannel(Channel):
    def __init__(self, bot_token: str, chat_id: str) -> None:
        if not bot_token:
            raise ValueError("TelegramChannel requires a non-empty bot_token")
        if not chat_id:
            raise ValueError("TelegramChannel requires a non-empty chat_id")
        self._token = bot_token
        self._chat_id = chat_id
        self._url = f"https://api.telegram.org/bot{bot_token}/sendMessage"

    @property
    def name(self) -> str:
        return "telegram"

    async def send(self, match: AlertMatch) -> None:
        payload = {
            "chat_id": self._chat_id,
            "text": _build_text(match),
            "parse_mode": "MarkdownV2",
        }
        body = json.dumps(payload).encode()
        req = urllib.request.Request(
            self._url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:  # noqa: S310
                data = json.loads(resp.read())
            if not data.get("ok"):
                log.warning(
                    "telegram API error  filter=%s  resp=%s", match.filter_id, data
                )
        except URLError as exc:
            log.warning("telegram send failed  filter=%s  err=%s", match.filter_id, exc)
        except Exception as exc:
            log.warning("telegram send error  filter=%s  err=%s", match.filter_id, exc)
