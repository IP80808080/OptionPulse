"""Tests for TelegramDeliveryConsumer — paid-tier + allowlist routing to paid channel."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

from services.delivery.telegram.consumer import TelegramDeliveryConsumer


class FakeMsg:
    def __init__(self, value):
        self.value = value


class FakeConsumer:
    def __init__(self, msgs):
        self._msgs = list(msgs)

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not self._msgs:
            raise StopAsyncIteration
        return self._msgs.pop(0)


def _consumer(manager=None, msgs=None):
    mgr = manager or MagicMock()
    mgr.post_to_paid_channel = AsyncMock(return_value=True)
    consumer = FakeConsumer(msgs) if msgs is not None else None
    return TelegramDeliveryConsumer(mgr, consumer=consumer), mgr


def _ev(signal_type, tier_min):
    return {"signal_type": signal_type, "symbol": "NIFTY", "tier_min": tier_min, "source": "kite"}


def test_handle_posts_paid_tier_allowed_signal():
    consumer, mgr = _consumer()
    asyncio.run(consumer._handle(_ev("OI_SPIKE", 1)))
    mgr.post_to_paid_channel.assert_awaited_once()


def test_handle_skips_youtube_sentiment_not_in_allowlist():
    consumer, mgr = _consumer()
    asyncio.run(consumer._handle(_ev("YOUTUBE_SENTIMENT", 1)))
    mgr.post_to_paid_channel.assert_not_awaited()


def test_handle_skips_non_paid_tier():
    consumer, mgr = _consumer()
    asyncio.run(consumer._handle(_ev("OI_SPIKE", 0)))  # founder-only (tier_min=0)
    mgr.post_to_paid_channel.assert_not_awaited()


def test_handle_posts_trial_grade_to_paid_channel():
    # BUG-21: paid ⊇ trial — a trial-grade (tier_min=2) allowlist signal IS posted to the
    # paid channel (the old `!= 1` wrongly dropped it).
    consumer, mgr = _consumer()
    asyncio.run(consumer._handle(_ev("OI_SPIKE", 2)))
    mgr.post_to_paid_channel.assert_awaited_once()


def test_run_drains_injected_consumer():
    msgs = [
        FakeMsg(_ev("OI_SPIKE", 1)),       # posted
        FakeMsg(_ev("YOUTUBE_SENTIMENT", 1)),  # skipped (allowlist)
        FakeMsg(_ev("PCR_EXTREME", 0)),    # skipped (tier)
        FakeMsg(_ev("BLOCK_DEAL", 1)),     # posted
    ]
    consumer, mgr = _consumer(msgs=msgs)
    asyncio.run(consumer.run())
    assert mgr.post_to_paid_channel.await_count == 2
