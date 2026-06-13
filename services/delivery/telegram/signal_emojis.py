"""Emoji map for every signal type, used to decorate Telegram messages.

Covers all 25 canonical signal types plus the TELEGRAM_OPERATOR bonus signal.

NOTE: the PLAYBOOK spec map omitted SWEEP (a canonical signal type) — added here
so the all-25 completeness check holds.
"""

SIGNAL_EMOJIS: dict[str, str] = {
    "OI_SPIKE": "📈", "OI_VELOCITY": "⚡", "OI_DRAIN": "📉",
    "PCR_EXTREME": "⚠️", "PCR_TREND": "📊",
    "SWEEP": "🌊",
    "BLOCK_DEAL": "💰", "BULK_DEAL": "🔔",
    "GEX_FLIP": "🔄", "GEX_EXTREME": "🎯",
    "MAX_PAIN_DIVERGENCE": "🧲",
    "INDIA_VIX_SPIKE": "🌪️", "INDIA_VIX_THRESHOLD": "🔥",
    "IV_PERCENTILE_EXTREME": "📐",
    "PUT_WRITING": "🛡️", "CALL_WRITING": "🚧",
    "SHORT_COVER": "📈", "LONG_UNWIND": "🏃",
    "FII_CAPITULATION": "🏦", "FII_ACCUMULATION": "💎",
    "INSIDER_BUY": "👔", "DELIVERY_SPIKE": "📦",
    "SECTOR_ROTATION": "🔀", "EXPIRY_SETUP": "⏰",
    "YOUTUBE_SENTIMENT": "🎬", "TELEGRAM_OPERATOR": "📢",
}


def emoji_for(signal_type: str) -> str:
    """Return the emoji for a signal type, or a neutral default."""
    return SIGNAL_EMOJIS.get(signal_type, "•")
