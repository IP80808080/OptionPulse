"""
FounderAlertRouter — priority routing + dedup + format for all 25 signal types.

Priority tiers determine which channels receive the alert:
  URGENT → WhatsApp + Telegram + Desktop (Pushover)
  HIGH   → WhatsApp + Telegram
  NORMAL → Telegram only
  DIGEST → Telegram only (batched context signals)

Deduplication: 30-minute Valkey TTL per (signal_type, symbol, strike) prevents
alert fatigue during sustained OI buildup or repeated PCR extremes.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pushover import PushoverSender
    from .telegram_bot import FounderTelegramBot
    from .whatsapp import WhatsAppSender

log = logging.getLogger(__name__)

PRIORITY_MAP: dict[str, str] = {
    "OI_VELOCITY":          "URGENT",
    "GEX_FLIP":             "URGENT",
    "INDIA_VIX_SPIKE":      "URGENT",
    "BLOCK_DEAL":           "HIGH",
    "OI_SPIKE":             "HIGH",
    "PCR_EXTREME":          "HIGH",
    "INDIA_VIX_THRESHOLD":  "HIGH",
    "FII_CAPITULATION":     "HIGH",
    "SHORT_COVER":          "NORMAL",
    "LONG_UNWIND":          "NORMAL",
    "FII_ACCUMULATION":     "NORMAL",
    "BULK_DEAL":            "NORMAL",
    "INSIDER_BUY":          "NORMAL",
    "DELIVERY_SPIKE":       "NORMAL",
    "SECTOR_ROTATION":      "NORMAL",
    "OI_DRAIN":             "NORMAL",
    "PCR_TREND":            "NORMAL",
    "SWEEP":                "NORMAL",
    "GEX_EXTREME":          "NORMAL",
    "MAX_PAIN_DIVERGENCE":  "NORMAL",
    "IV_PERCENTILE_EXTREME": "NORMAL",
    "PUT_WRITING":          "NORMAL",
    "CALL_WRITING":         "NORMAL",
    "EXPIRY_SETUP":         "DIGEST",
    "YOUTUBE_SENTIMENT":    "DIGEST",
    "TELEGRAM_OPERATOR":    "DIGEST",
    # Operational (jugaad broker-token manager) — not market signals:
    "BROKER_TOKEN_FAILURE": "URGENT",
    "BROKER_TOKEN_WARN":    "HIGH",
    "BROKER_TOKEN_DIGEST":  "DIGEST",
}

CHANNEL_MAP: dict[str, list[str]] = {
    "URGENT": ["whatsapp", "telegram", "desktop"],
    "HIGH":   ["whatsapp", "telegram"],
    "NORMAL": ["telegram"],
    "DIGEST": ["telegram"],
}

DEDUP_TTL_SECONDS = 1800  # 30 minutes


class FounderAlertRouter:
    def __init__(
        self,
        whatsapp: "WhatsAppSender | None" = None,
        telegram_bot: "FounderTelegramBot | None" = None,
        pushover: "PushoverSender | None" = None,
        valkey=None,
    ) -> None:
        self.whatsapp = whatsapp
        self.telegram_bot = telegram_bot
        self.pushover = pushover
        self._valkey = valkey

    async def route(self, event: dict) -> None:
        signal_type = event.get("signal_type", "")
        priority = PRIORITY_MAP.get(signal_type, "NORMAL")

        dedup_key = (
            f"founder:alert:dedup:{signal_type}"
            f":{event.get('symbol', '')}"
            f":{event.get('strike', '')}"
        )
        if self._valkey and self._valkey.get(dedup_key):
            log.debug("deduped signal=%s symbol=%s", signal_type, event.get("symbol"))
            return
        if self._valkey:
            self._valkey.set(dedup_key, "1", ex=DEDUP_TTL_SECONDS)

        channels = CHANNEL_MAP[priority]
        tasks = []
        for channel in channels:
            tasks.append(self._send_to_channel(channel, event, priority))
        if tasks:
            await asyncio.gather(*tasks)

    async def _send_to_channel(self, channel: str, event: dict, priority: str) -> None:
        try:
            if channel == "whatsapp" and self.whatsapp:
                msg = self.format_short(event)
                self.whatsapp.send(msg)
            elif channel == "telegram" and self.telegram_bot:
                await self.telegram_bot.send_signal(event, self)
            elif channel == "desktop" and self.pushover:
                title = f"{event.get('signal_type', '')} — {event.get('symbol', '')}"
                msg = self.format_short(event)
                self.pushover.send(title, msg, priority)
        except Exception:
            log.exception("channel=%s send failed signal=%s", channel, event.get("signal_type"))

    def format_short(self, event: dict) -> str:
        """Format alert ≤160 chars for WhatsApp/SMS delivery."""
        sig = event.get("signal_type", "")
        # Operational alerts carry their own pre-formatted (redacted) message.
        if sig.startswith("BROKER_TOKEN") and event.get("message"):
            msg = str(event["message"])
            return msg if len(msg) <= 160 else msg[:157] + "..."
        symbol = event.get("symbol", "")
        strike = event.get("strike")
        option_type = event.get("option_type", "")
        vix = event.get("india_vix")
        pcr = event.get("pcr")
        oi_change = event.get("oi_change")
        gex = event.get("gex_total")
        confidence = event.get("confidence")

        parts = [sig, symbol]
        if strike:
            parts.append(f"{int(strike)}{option_type}")

        detail = ""
        if oi_change and sig in ("OI_SPIKE", "OI_VELOCITY", "OI_DRAIN"):
            detail = f"+{oi_change // 100000:.0f}L OI" if oi_change > 0 else f"{oi_change // 100000:.0f}L OI"
        elif gex and sig in ("GEX_FLIP", "GEX_EXTREME"):
            detail = f"GEX={gex:+.1e}"
        elif sig == "MAX_PAIN_DIVERGENCE":
            mp = event.get("max_pain")
            detail = f"MaxPain={int(mp) if mp else '?'}"
        elif confidence:
            detail = f"conf={int(confidence)}%"

        suffix_parts = []
        if vix:
            suffix_parts.append(f"VIX={vix:.1f}")
        if pcr:
            suffix_parts.append(f"PCR={pcr:.2f}")

        core = " ".join(filter(None, parts))
        if detail:
            core += f": {detail}"
        if suffix_parts:
            core += ". " + " ".join(suffix_parts)

        if len(core) > 160:
            core = core[:157] + "..."
        return core

    def format_rich(self, event: dict) -> str:
        """Format alert as Telegram Markdown with full signal context."""
        sig = event.get("signal_type", "")
        symbol = event.get("symbol", "")
        strike = event.get("strike")
        option_type = event.get("option_type", "")
        confidence = event.get("confidence", 0)
        vix = event.get("india_vix")
        fii = event.get("fii_net_today")
        dte = event.get("days_to_expiry")
        oi_change = event.get("oi_change")
        gex = event.get("gex_total")
        pcr = event.get("pcr")

        _EMOJI = {
            "URGENT": "🚨", "HIGH": "⚡", "NORMAL": "📊", "DIGEST": "📋",
        }
        priority = PRIORITY_MAP.get(sig, "NORMAL")
        emoji = _EMOJI[priority]

        lines = [
            f"{emoji} *{sig}* — {symbol}",
        ]
        if strike:
            lines.append(f"Strike: `{int(strike)}{option_type}`")
        lines.append(f"Confidence: `{int(confidence)}%`")

        if oi_change:
            lines.append(f"OI Δ: `{oi_change:+,}` lots")
        if gex:
            lines.append(f"GEX: `{gex:+.2e}`")
        if pcr:
            lines.append(f"PCR: `{pcr:.2f}`")
        if vix:
            lines.append(f"India VIX: `{vix:.1f}`")
        if fii is not None:
            lines.append(f"FII Net: `₹{fii:+,.0f}Cr`")
        if dte is not None:
            lines.append(f"DTE: `{dte}d`")

        return "\n".join(lines)
