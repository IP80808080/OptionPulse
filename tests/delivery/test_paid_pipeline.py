"""
Tests for PaidTierSignalPipeline (PAID.1).

Covers the two things this layer adds — the instrument-universe filter and the
15-minute delay queue — plus the boundary-guardian conditions for the first
public-paid redistribution step:

  • B-DATA-1: an uncleared source (nse_hidden/bse/shoonya/alice) is dropped at
    ingest and never enters the delay queue (condition 1);
  • B-CMP-3: ``deliver`` takes only an event dict — no subscriber identity
    (condition 2); subscriber fan-out + daily cap stay in the delegated emailer;
  • B-AI-1: the event dict is not mutated between ingest and delegation
    (condition 3);
  • the 15-min (900s) delay floor holds for every enqueued item (condition 4).

Coroutines are driven via asyncio.run inside sync test functions so the module
needs no pytest-asyncio (the delivery/-k CI jobs collect the whole tree without
it); no test name contains the substrings delivery/billing/auth, so those jobs
deselect rather than run these. Time is injected (no freezegun).
"""

from __future__ import annotations

import asyncio
import inspect
import json

from services.delivery.paid.pipeline import (
    DELAY_QUEUE_KEY,
    DELAY_SECONDS,
    PaidTierSignalPipeline,
)

UNIVERSE = ["NIFTY", "BANKNIFTY", "RELIANCE", "TCS"]


def _event(**over) -> dict:
    base = {
        "signal_type": "OI_SPIKE",
        "symbol": "NIFTY",
        "confidence": 75,
        "source": "kite",
        "tier_min": 1,
        "narrative": "NIFTY 23000CE OI added 45L lots in 10 minutes.",
    }
    base.update(over)
    return base


class _FakeValkey:
    """Minimal sorted-set fake: zadd / zrangebyscore / zremrangebyscore."""

    def __init__(self) -> None:
        self.z: dict[str, dict[str, float]] = {}

    def zadd(self, key, mapping):
        self.z.setdefault(key, {}).update(mapping)

    def zrangebyscore(self, key, lo, hi):
        items = self.z.get(key, {})
        return [m for m, s in sorted(items.items(), key=lambda kv: kv[1]) if lo <= s <= hi]

    def zremrangebyscore(self, key, lo, hi):
        items = self.z.get(key, {})
        for m in [m for m, s in items.items() if lo <= s <= hi]:
            del items[m]

    def count(self, key=DELAY_QUEUE_KEY) -> int:
        return len(self.z.get(key, {}))


class _RecordingEmail:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def process_enriched_event(self, event: dict) -> None:
        self.events.append(event)


class _RecordingTelegram:
    def __init__(self) -> None:
        self.events: list[dict] = []

    async def post_to_paid_channel(self, event: dict) -> bool:
        self.events.append(event)
        return True


def _pipeline(now=None):
    vk, email, tg = _FakeValkey(), _RecordingEmail(), _RecordingTelegram()
    pipe = PaidTierSignalPipeline(vk, email, tg, universe=UNIVERSE, now=now)
    return pipe, vk, email, tg


# ── 15-minute delay (injected clock, no freezegun) ────────────────────────────


def test_event_delivered_only_after_900s():
    clock = {"t": 1000.0}
    pipe, vk, email, tg = _pipeline(now=lambda: clock["t"])

    assert pipe.ingest_from_enriched(_event()) is True
    assert vk.count() == 1

    # T = 899s after ingest → not yet due
    clock["t"] = 1000.0 + 899
    assert asyncio.run(pipe.drain_delay_queue()) == 0
    assert vk.count() == 1
    assert email.events == [] and tg.events == []

    # T = 900s → due
    clock["t"] = 1000.0 + 900
    assert asyncio.run(pipe.drain_delay_queue()) == 1
    assert vk.count() == 0
    assert len(email.events) == 1 and len(tg.events) == 1


def test_enqueued_score_is_at_least_now_plus_900():
    """Condition 4: the 15-min delay floor holds for every enqueued item."""
    pipe, vk, _, _ = _pipeline(now=lambda: 5000.0)
    pipe.ingest_from_enriched(_event())
    score = list(vk.z[DELAY_QUEUE_KEY].values())[0]
    assert score >= 5000.0 + DELAY_SECONDS


def test_delay_queue_persists_across_restart():
    """Valkey ZADD is durable: a fresh pipeline over the same store still drains it."""
    clock = {"t": 2000.0}
    vk, email, tg = _FakeValkey(), _RecordingEmail(), _RecordingTelegram()
    p1 = PaidTierSignalPipeline(vk, email, tg, universe=UNIVERSE, now=lambda: clock["t"])
    p1.ingest_from_enriched(_event())

    # "restart" — new pipeline instance, same Valkey store, clock advanced past delay
    clock["t"] = 2000.0 + 900
    p2 = PaidTierSignalPipeline(vk, email, tg, universe=UNIVERSE, now=lambda: clock["t"])
    assert asyncio.run(p2.drain_delay_queue()) == 1


# ── pre-filters ───────────────────────────────────────────────────────────────


def test_confidence_below_floor_discarded():
    pipe, vk, _, _ = _pipeline()
    assert pipe.ingest_from_enriched(_event(confidence=55)) is False
    assert vk.count() == 0


def test_signal_type_not_allowed_discarded():
    pipe, vk, _, _ = _pipeline()
    # GEX_FLIP is a founder-only signal, not in the paid allowlist
    assert pipe.ingest_from_enriched(_event(signal_type="GEX_FLIP")) is False
    assert vk.count() == 0


def test_symbol_not_in_universe_discarded():
    pipe, vk, _, _ = _pipeline()
    assert pipe.ingest_from_enriched(_event(symbol="ZEEL")) is False
    assert vk.count() == 0


def test_founder_only_signal_discarded():
    # BUG-20: founder-only is tier_min=0 (the premium edge) — it must NEVER enter the paid
    # queue. (The old code wrongly treated tier_min=2 as founder-only and dropped it.)
    pipe, vk, _, _ = _pipeline()
    assert pipe.ingest_from_enriched(_event(tier_min=0)) is False
    assert vk.count() == 0


def test_trial_grade_signal_reaches_paid_queue():
    # BUG-20: paid ⊇ trial — a trial-grade (tier_min=2) paid-allowlist signal IS queued for
    # paid delivery (the old `> 1` wrongly discarded it).
    pipe, vk, _, _ = _pipeline()
    assert pipe.ingest_from_enriched(_event(tier_min=2)) is True
    assert vk.count() == 1


# ── B-DATA-1: uncleared source dropped at ingest (condition 1) ────────────────


def test_uncleared_source_never_enters_queue():
    pipe, vk, _, _ = _pipeline()
    for src in ("nse_hidden", "nse", "bse", "shoonya", "alice"):
        assert pipe.ingest_from_enriched(_event(source=src)) is False
    assert vk.count() == 0


def test_cleared_sources_are_queued():
    for src in ("kite", "bhavcopy", "nse_bhavcopy"):
        pipe, vk, _, _ = _pipeline()
        assert pipe.ingest_from_enriched(_event(source=src)) is True
        assert vk.count() == 1


# ── B-CMP-3 (condition 2) + delegation ────────────────────────────────────────


def test_deliver_takes_only_an_event_dict():
    """Condition 2: deliver carries no subscriber identity parameter."""
    params = list(inspect.signature(PaidTierSignalPipeline.deliver).parameters)
    assert params == ["self", "event"]


def test_delivery_delegates_to_emailer_and_telegram():
    pipe, _, email, tg = _pipeline(now=lambda: 0.0)
    asyncio.run(pipe.deliver(_event()))
    # subscriber fan-out + 20/day cap live inside the emailer (tier-gated), not here
    assert len(email.events) == 1
    assert len(tg.events) == 1


def test_one_channel_failure_does_not_block_the_other():
    vk = _FakeValkey()

    class _BoomEmail:
        def process_enriched_event(self, event):
            raise RuntimeError("listmonk down")

    tg = _RecordingTelegram()
    pipe = PaidTierSignalPipeline(vk, _BoomEmail(), tg, universe=UNIVERSE, now=lambda: 0.0)
    asyncio.run(pipe.deliver(_event()))  # must not raise
    assert len(tg.events) == 1  # telegram still delivered


# ── B-AI-1: event dict is not mutated between ingest and delegation (cond 3) ──


def test_event_not_mutated_through_pipeline():
    clock = {"t": 100.0}
    pipe, _, email, tg = _pipeline(now=lambda: clock["t"])
    original = _event()
    snapshot = json.dumps(original, sort_keys=True)

    pipe.ingest_from_enriched(original)
    assert json.dumps(original, sort_keys=True) == snapshot  # ingest did not mutate

    clock["t"] = 100.0 + 900
    asyncio.run(pipe.drain_delay_queue())
    # the dict delivered downstream equals the ingested dict (no field added/changed)
    assert email.events[0] == original
    assert tg.events[0] == original


# ── universe loads from the shipped config ────────────────────────────────────


def test_default_universe_loads_from_config():
    vk, email, tg = _FakeValkey(), _RecordingEmail(), _RecordingTelegram()
    pipe = PaidTierSignalPipeline(vk, email, tg)  # no universe= → load the yaml
    u = pipe.universe
    assert {"NIFTY", "BANKNIFTY", "FINNIFTY", "RELIANCE"} <= u
    assert "ZEEL" not in u  # intentionally excluded — the negative-case symbol
