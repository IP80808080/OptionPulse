"""
DiscordChannel — delivers alerts as Discord webhook embeds.

Formatting rules (B-AI-1):
  - Narrative text is reproduced verbatim from EnrichedEvent.narrative
    (already passed through the advice_filter in the enrichment stage).
  - Embed title/description describe the event — never predict or advise.
  - No "bullish/bearish/smart money/target/should" phrasing added here.
"""

from __future__ import annotations

import json
import logging
import urllib.request
from urllib.error import URLError

from ..models import AlertMatch
from .base import Channel

log = logging.getLogger(__name__)

_EMOJI = {"sweep": "🌊", "block": "🧱", "single": "📌"}
_SIDE_EMOJI = {"bid": "🔴", "ask": "🟢", "mid": "⚪"}


def _format_premium(usd: float) -> str:
    if usd >= 1_000_000:
        return f"${usd / 1_000_000:.1f}M"
    if usd >= 1_000:
        return f"${usd / 1_000:.0f}k"
    return f"${usd:.0f}"


def _build_payload(match: AlertMatch) -> dict:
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

    title = f"{_EMOJI.get(cls_, '🔔')} {ticker} — {_format_premium(premium)} {cls_.upper()}"
    description_parts = [
        f"{_SIDE_EMOJI.get(side, '⚪')} {contracts:,} contracts · {right} ${strike:.0f} · exp {expiry}",
        f"IV {iv_pct:.0f}th pct"
        + (f" · earnings in {dte}d" if dte is not None else "")
        + (f" · {f4b} insider buys / {f4s} sells (30d)" if (f4b or f4s) else ""),
    ]
    if narrative:
        description_parts.append(f"\n_{narrative}_")
    if is_sim:
        description_parts.append("\n*(simulated data)*")

    color = {"sweep": 0xF4A460, "block": 0x4169E1, "single": 0x808080}.get(cls_, 0x808080)

    return {
        "embeds": [
            {
                "title": title,
                "description": "\n".join(description_parts),
                "color": color,
                "footer": {"text": f"filter: {match.label}  •  id: {ev.get('id', '')}"},
            }
        ]
    }


class DiscordChannel(Channel):
    def __init__(self, webhook_url: str) -> None:
        if not webhook_url:
            raise ValueError("DiscordChannel requires a non-empty webhook_url")
        self._url = webhook_url

    @property
    def name(self) -> str:
        return "discord"

    async def send(self, match: AlertMatch) -> None:
        payload = _build_payload(match)
        body = json.dumps(payload).encode()
        req = urllib.request.Request(
            self._url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:  # noqa: S310
                status = resp.status
            if status not in (200, 204):
                log.warning("discord webhook returned %s for filter=%s", status, match.filter_id)
        except URLError as exc:
            log.warning("discord send failed  filter=%s  err=%s", match.filter_id, exc)
        except Exception as exc:
            log.warning("discord send error  filter=%s  err=%s", match.filter_id, exc)
