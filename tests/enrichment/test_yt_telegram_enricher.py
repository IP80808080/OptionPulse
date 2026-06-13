"""
Tests for YTTelegramEnricher (P2.3).

Covers the YOUTUBE_SENTIMENT confidence + trusted-channel gates, the
TELEGRAM_OPERATOR operator-pattern gate with multi-channel confidence boosting,
tier_min=0 on both, the B-AI-1 narrative fallback (a transcript snippet that
trips the advice-filter degrades to a safe form), and that both emitted
narratives pass the live advice-filter.
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock

from services.enrichment.advice_filter import FILTER
from services.enrichment.yt_telegram_enricher import YTTelegramEnricher


def _emitted(kafka: MagicMock) -> list[dict]:
    return [json.loads(call.args[1]) for call in kafka.send.call_args_list]


def _enricher(kafka, multi_channel=False):
    det = YTTelegramEnricher(kafka_producer=kafka)
    det._multi_channel_same_ticker = lambda ticker: multi_channel
    return det


# ── YOUTUBE_SENTIMENT ────────────────────────────────────────────────────────


def test_youtube_sentiment_emitted_for_trusted_high_confidence():
    kafka = MagicMock()
    det = _enricher(kafka)
    det.process_youtube_mention(
        {
            "channel": "ET_NOW",
            "ticker": "RELIANCE",
            "text_snippet": "RELIANCE in focus this morning",
            "confidence": 0.75,
        }
    )
    events = _emitted(kafka)
    assert len(events) == 1
    assert events[0]["signal_type"] == "YOUTUBE_SENTIMENT"
    assert events[0]["symbol"] == "RELIANCE"
    assert events[0]["confidence"] == 75.0
    assert events[0]["tier_min"] == 0


def test_youtube_not_emitted_below_confidence_threshold():
    kafka = MagicMock()
    det = _enricher(kafka)
    det.process_youtube_mention(
        {
            "channel": "ET_NOW",
            "ticker": "RELIANCE",
            "text_snippet": "passing mention",
            "confidence": 0.65,
        }
    )
    assert kafka.send.call_count == 0


def test_youtube_not_emitted_for_untrusted_channel():
    kafka = MagicMock()
    det = _enricher(kafka)
    det.process_youtube_mention(
        {
            "channel": "RANDOM_TIPSTER",
            "ticker": "RELIANCE",
            "text_snippet": "high confidence but untrusted",
            "confidence": 0.95,
        }
    )
    assert kafka.send.call_count == 0


# ── TELEGRAM_OPERATOR ────────────────────────────────────────────────────────


def test_telegram_operator_emitted_for_operator_pattern():
    kafka = MagicMock()
    det = _enricher(kafka, multi_channel=False)
    det.process_telegram_mention(
        {
            "channel": "nifty_options_flow",
            "tickers": ["TATAMOTORS", "SBIN"],
            "is_operator_pattern": True,
        }
    )
    events = _emitted(kafka)
    assert len(events) == 1
    assert events[0]["signal_type"] == "TELEGRAM_OPERATOR"
    assert events[0]["symbol"] == "TATAMOTORS"
    assert events[0]["confidence"] == 65.0  # single channel
    assert events[0]["tier_min"] == 0


def test_telegram_operator_not_emitted_without_pattern():
    kafka = MagicMock()
    det = _enricher(kafka)
    det.process_telegram_mention(
        {
            "channel": "nifty_options_flow",
            "tickers": ["TATAMOTORS"],
            "is_operator_pattern": False,
        }
    )
    assert kafka.send.call_count == 0


def test_telegram_operator_not_emitted_without_tickers():
    kafka = MagicMock()
    det = _enricher(kafka)
    det.process_telegram_mention(
        {"channel": "x", "tickers": [], "is_operator_pattern": True}
    )
    assert kafka.send.call_count == 0


def test_telegram_multi_channel_boosts_confidence():
    kafka = MagicMock()
    det = _enricher(kafka, multi_channel=True)  # same ticker across channels in 1h
    det.process_telegram_mention(
        {
            "channel": "nifty_options_flow",
            "tickers": ["TATAMOTORS"],
            "is_operator_pattern": True,
        }
    )
    assert _emitted(kafka)[0]["confidence"] == 80.0  # boosted


# ── B-AI-1 narrative safety ──────────────────────────────────────────────────


def test_youtube_narrative_falls_back_when_snippet_trips_filter():
    kafka = MagicMock()
    det = _enricher(kafka)
    # snippet contains a banned advisory term ("target") — must degrade to safe form
    det.process_youtube_mention(
        {
            "channel": "ZEE_BIZ",
            "ticker": "INFY",
            "text_snippet": "analyst sees target of 2000",
            "confidence": 0.9,
        }
    )
    narrative = _emitted(kafka)[0]["narrative"]
    assert "target" not in narrative.lower()
    assert narrative == "ZEE_BIZ transcript mentioned INFY."
    assert FILTER.check(narrative).passed


def test_both_narratives_pass_advice_filter():
    kafka = MagicMock()
    det = _enricher(kafka, multi_channel=True)
    det.process_youtube_mention(
        {
            "channel": "CNBCTV18",
            "ticker": "HDFCBANK",
            "text_snippet": "HDFCBANK results due today",
            "confidence": 0.8,
        }
    )
    det.process_telegram_mention(
        {
            "channel": "dalal_street_analysis",
            "tickers": ["SBIN", "PNB"],
            "is_operator_pattern": True,
        }
    )
    for ev in _emitted(kafka):
        result = FILTER.check(ev["narrative"])
        assert result.passed, f"violations in {ev['signal_type']}: {result.violations}"
