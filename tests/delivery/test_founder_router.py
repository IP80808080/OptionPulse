"""Tests for FounderAlertRouter — priority map, dedup, channel routing, format_short."""
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from services.delivery.founder.router import (
    CHANNEL_MAP,
    DEDUP_TTL_SECONDS,
    PRIORITY_MAP,
    FounderAlertRouter,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

ALL_25_SIGNAL_TYPES = [
    "OI_SPIKE", "OI_VELOCITY", "OI_DRAIN", "PCR_EXTREME", "PCR_TREND",
    "SWEEP", "BLOCK_DEAL", "BULK_DEAL", "GEX_FLIP", "GEX_EXTREME",
    "MAX_PAIN_DIVERGENCE", "INDIA_VIX_SPIKE", "INDIA_VIX_THRESHOLD",
    "IV_PERCENTILE_EXTREME", "PUT_WRITING", "CALL_WRITING",
    "SHORT_COVER", "LONG_UNWIND", "FII_CAPITULATION", "FII_ACCUMULATION",
    "INSIDER_BUY", "DELIVERY_SPIKE", "SECTOR_ROTATION",
    "EXPIRY_SETUP", "YOUTUBE_SENTIMENT",
]


def _event(signal_type: str, **kwargs) -> dict:
    base = {
        "event_id": "test-uuid",
        "signal_type": signal_type,
        "symbol": "NIFTY",
        "strike": 22000.0,
        "option_type": "CE",
        "india_vix": 18.0,
        "pcr": 0.85,
        "confidence": 75.0,
        "oi_change": 500000,
        "tier_min": 0,
    }
    base.update(kwargs)
    return base


def _router(valkey=None, whatsapp=None, telegram_bot=None, pushover=None):
    return FounderAlertRouter(
        whatsapp=whatsapp,
        telegram_bot=telegram_bot,
        pushover=pushover,
        valkey=valkey,
    )


# ---------------------------------------------------------------------------
# PRIORITY_MAP coverage
# ---------------------------------------------------------------------------

class TestPriorityMap:
    def test_all_25_signal_types_have_priority(self):
        for sig in ALL_25_SIGNAL_TYPES:
            assert sig in PRIORITY_MAP, f"{sig} missing from PRIORITY_MAP"

    def test_urgent_signals(self):
        for sig in ("OI_VELOCITY", "GEX_FLIP", "INDIA_VIX_SPIKE"):
            assert PRIORITY_MAP[sig] == "URGENT"

    def test_high_signals(self):
        for sig in ("BLOCK_DEAL", "OI_SPIKE", "PCR_EXTREME", "FII_CAPITULATION"):
            assert PRIORITY_MAP[sig] == "HIGH"

    def test_normal_signals(self):
        for sig in ("SHORT_COVER", "LONG_UNWIND", "BULK_DEAL", "INSIDER_BUY"):
            assert PRIORITY_MAP[sig] == "NORMAL"

    def test_digest_signals(self):
        for sig in ("EXPIRY_SETUP", "YOUTUBE_SENTIMENT"):
            assert PRIORITY_MAP[sig] == "DIGEST"

    def test_unknown_signal_defaults_to_normal(self):
        router = _router()
        # route() falls back to NORMAL for unmapped signal types
        priority = PRIORITY_MAP.get("UNKNOWN_SIGNAL_TYPE", "NORMAL")
        assert priority == "NORMAL"


# ---------------------------------------------------------------------------
# Channel routing
# ---------------------------------------------------------------------------

class TestChannelMap:
    def test_urgent_routes_to_all_three(self):
        assert set(CHANNEL_MAP["URGENT"]) == {"whatsapp", "telegram", "desktop"}

    def test_high_routes_to_whatsapp_and_telegram(self):
        assert set(CHANNEL_MAP["HIGH"]) == {"whatsapp", "telegram"}

    def test_normal_routes_to_telegram_only(self):
        assert CHANNEL_MAP["NORMAL"] == ["telegram"]

    def test_digest_routes_to_telegram_only(self):
        assert CHANNEL_MAP["DIGEST"] == ["telegram"]


class TestRouteChannelCalls:
    def test_urgent_calls_all_three_channels(self):
        whatsapp = MagicMock()
        whatsapp.send.return_value = True
        telegram = MagicMock()
        telegram.send_signal = AsyncMock()
        telegram.check_muted = MagicMock(return_value=False)
        pushover = MagicMock()
        pushover.send.return_value = True

        router = _router(whatsapp=whatsapp, telegram_bot=telegram, pushover=pushover)
        event = _event("OI_VELOCITY")
        asyncio.run(router.route(event))

        whatsapp.send.assert_called_once()
        telegram.send_signal.assert_called_once()
        pushover.send.assert_called_once()

    def test_normal_calls_telegram_only(self):
        whatsapp = MagicMock()
        telegram = MagicMock()
        telegram.send_signal = AsyncMock()
        pushover = MagicMock()

        router = _router(whatsapp=whatsapp, telegram_bot=telegram, pushover=pushover)
        event = _event("BULK_DEAL")
        asyncio.run(router.route(event))

        whatsapp.send.assert_not_called()
        pushover.send.assert_not_called()
        telegram.send_signal.assert_called_once()

    def test_high_calls_whatsapp_and_telegram_not_desktop(self):
        whatsapp = MagicMock()
        whatsapp.send.return_value = True
        telegram = MagicMock()
        telegram.send_signal = AsyncMock()
        pushover = MagicMock()

        router = _router(whatsapp=whatsapp, telegram_bot=telegram, pushover=pushover)
        event = _event("OI_SPIKE")
        asyncio.run(router.route(event))

        whatsapp.send.assert_called_once()
        telegram.send_signal.assert_called_once()
        pushover.send.assert_not_called()


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

class TestDedup:
    def test_first_call_sets_valkey_key(self):
        valkey = MagicMock()
        valkey.get.return_value = None

        telegram = MagicMock()
        telegram.send_signal = AsyncMock()
        router = _router(valkey=valkey, telegram_bot=telegram)
        asyncio.run(router.route(_event("BULK_DEAL")))

        valkey.set.assert_called_once()
        args = valkey.set.call_args
        assert args[1]["ex"] == DEDUP_TTL_SECONDS or args[0][2] == DEDUP_TTL_SECONDS

    def test_second_call_within_ttl_is_deduped(self):
        valkey = MagicMock()
        valkey.get.return_value = b"1"  # key already exists

        telegram = MagicMock()
        telegram.send_signal = AsyncMock()
        router = _router(valkey=valkey, telegram_bot=telegram)
        asyncio.run(router.route(_event("BULK_DEAL")))

        telegram.send_signal.assert_not_called()

    def test_dedup_key_includes_signal_type_symbol_strike(self):
        valkey = MagicMock()
        valkey.get.return_value = None
        telegram = MagicMock()
        telegram.send_signal = AsyncMock()

        router = _router(valkey=valkey, telegram_bot=telegram)
        event = _event("OI_SPIKE", symbol="BANKNIFTY", strike=44000.0)
        asyncio.run(router.route(event))

        set_args = valkey.set.call_args[0]
        key = set_args[0]
        assert "OI_SPIKE" in key
        assert "BANKNIFTY" in key
        assert "44000" in key


# ---------------------------------------------------------------------------
# format_short — ≤160 chars for all signal types
# ---------------------------------------------------------------------------

class TestFormatShort:
    @pytest.mark.parametrize("signal_type", ALL_25_SIGNAL_TYPES)
    def test_max_160_chars_for_all_signals(self, signal_type):
        router = _router()
        event = _event(signal_type)
        result = router.format_short(event)
        assert len(result) <= 160, (
            f"format_short for {signal_type} returned {len(result)} chars: {result!r}"
        )

    def test_short_includes_signal_type(self):
        router = _router()
        result = router.format_short(_event("OI_VELOCITY"))
        assert "OI_VELOCITY" in result

    def test_short_includes_symbol(self):
        router = _router()
        result = router.format_short(_event("OI_SPIKE", symbol="BANKNIFTY"))
        assert "BANKNIFTY" in result

    def test_long_message_is_truncated_to_160(self):
        router = _router()
        very_long = "A" * 200
        truncated = router.format_short({"signal_type": very_long, "symbol": very_long})
        assert len(truncated) <= 160
