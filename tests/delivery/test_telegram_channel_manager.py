"""Tests for TelegramChannelManager — public funnel, paid access control, emojis."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

from services.delivery.telegram.channel_manager import PUBLIC_POSTED_KEY, TelegramChannelManager
from services.delivery.telegram.signal_emojis import SIGNAL_EMOJIS

CANON_25 = [
    "OI_SPIKE", "OI_VELOCITY", "OI_DRAIN", "PCR_EXTREME", "PCR_TREND", "SWEEP",
    "BLOCK_DEAL", "BULK_DEAL", "GEX_FLIP", "GEX_EXTREME", "MAX_PAIN_DIVERGENCE",
    "INDIA_VIX_SPIKE", "INDIA_VIX_THRESHOLD", "IV_PERCENTILE_EXTREME", "PUT_WRITING",
    "CALL_WRITING", "SHORT_COVER", "LONG_UNWIND", "FII_CAPITULATION", "FII_ACCUMULATION",
    "INSIDER_BUY", "DELIVERY_SPIKE", "SECTOR_ROTATION", "EXPIRY_SETUP", "YOUTUBE_SENTIMENT",
]


class FakeValkey:
    def __init__(self):
        self.kv = {}

    def get(self, k):
        return self.kv.get(k)

    def set(self, k, v, ex=None):
        self.kv[k] = v


class FakeCursor:
    def __init__(self, row):
        self._row = row

    def execute(self, sql, params=None):
        pass

    def fetchone(self):
        return self._row


class FakePg:
    def __init__(self, row=None):
        self._row = row

    def cursor(self):
        return FakeCursor(self._row)


def _bot():
    b = MagicMock()
    b.send_message = AsyncMock()
    b.create_chat_invite_link = AsyncMock(return_value=MagicMock(invite_link="https://t.me/+abc123"))
    b.ban_chat_member = AsyncMock()
    b.unban_chat_member = AsyncMock()
    return b


def _mgr(bot=None, valkey=None, pg=None):
    mgr = TelegramChannelManager(valkey=valkey, pg_conn=pg, bot=bot or _bot())
    # avoid touching /run/secrets/ for channel IDs in tests
    mgr._public_id = lambda: "@optionpulse_public"
    mgr._paid_id = lambda: "@optionpulse_paid"
    return mgr


def _signal(signal_type="EXPIRY_SETUP", confidence=90.0, source="kite", **kw):
    ev = {
        "signal_type": signal_type,
        "symbol": "NIFTY",
        "confidence": confidence,
        "source": source,
        "narrative": "OI rose by 5,00,000 lots at the 22000 CE strike.",
        "india_vix": 14.0,
        "pcr": 0.9,
        "oi_change": 500000,
    }
    ev.update(kw)
    return ev


def test_all_25_signal_types_have_emoji():
    missing = [s for s in CANON_25 if s not in SIGNAL_EMOJIS]
    assert missing == [], f"missing emoji for: {missing}"


def test_public_post_only_once_per_day():
    valkey = FakeValkey()
    mgr = _mgr(valkey=valkey)

    first = asyncio.run(mgr.post_to_public_channel(_signal()))
    second = asyncio.run(mgr.post_to_public_channel(_signal()))

    assert first is True and second is False
    assert valkey.kv.get(PUBLIC_POSTED_KEY) == "1"
    mgr._bot.send_message.assert_awaited_once()


def test_format_public_message_three_lines_with_upgrade():
    mgr = _mgr()
    msg = mgr.format_public_message(_signal())
    lines = msg.split("\n")
    assert len(lines) == 3
    assert "optionpulse.in/upgrade" in msg


def test_public_post_skips_uncleared_source():
    mgr = _mgr(valkey=FakeValkey())
    assert asyncio.run(mgr.post_to_public_channel(_signal(source="nse_hidden"))) is False
    mgr._bot.send_message.assert_not_awaited()


def test_public_post_skips_weak_non_expiry_signal():
    mgr = _mgr(valkey=FakeValkey())
    assert asyncio.run(mgr.post_to_public_channel(_signal(signal_type="OI_SPIKE", confidence=70.0))) is False


def test_add_subscriber_mints_single_use_24h_invite():
    import time

    mgr = _mgr(valkey=FakeValkey(), pg=FakePg(row=(1,)))  # active subscription present
    url = asyncio.run(mgr.add_subscriber_to_paid_channel("paid@x.com"))

    assert url == "https://t.me/+abc123"
    kwargs = mgr._bot.create_chat_invite_link.await_args.kwargs
    assert kwargs["member_limit"] == 1
    assert kwargs["expire_date"] > int(time.time())
    assert mgr._valkey.kv["telegram:invite:paid@x.com"] == url


def test_add_subscriber_denied_without_active_subscription():
    mgr = _mgr(pg=FakePg(row=None))  # no active subscription
    assert asyncio.run(mgr.add_subscriber_to_paid_channel("nope@x.com")) is None
    mgr._bot.create_chat_invite_link.assert_not_awaited()


def test_remove_subscriber_bans_then_unbans():
    parent = MagicMock()
    parent.ban_chat_member = AsyncMock()
    parent.unban_chat_member = AsyncMock()
    mgr = _mgr(bot=parent)

    asyncio.run(mgr.remove_subscriber_from_paid_channel(555))

    names = [c[0] for c in parent.mock_calls]
    assert names.index("ban_chat_member") < names.index("unban_chat_member")


def test_paid_post_skips_uncleared_source():
    mgr = _mgr()
    assert asyncio.run(mgr.post_to_paid_channel(_signal(signal_type="OI_SPIKE", source="shoonya"))) is False
    mgr._bot.send_message.assert_not_awaited()


def test_paid_post_suppresses_directive_narrative():
    mgr = _mgr()
    bad = _signal(signal_type="OI_SPIKE", source="kite", narrative="NIFTY looks bullish, buy now")
    assert asyncio.run(mgr.post_to_paid_channel(bad)) is False
    mgr._bot.send_message.assert_not_awaited()


def test_paid_post_sends_clean_alert():
    mgr = _mgr()
    assert asyncio.run(mgr.post_to_paid_channel(_signal(signal_type="OI_SPIKE", source="kite"))) is True
    mgr._bot.send_message.assert_awaited_once()
