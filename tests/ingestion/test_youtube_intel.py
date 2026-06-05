"""
Tests for YouTubeIntelAdapter — mocked YouTubeTranscriptApi and Valkey.

Covers: ticker regex extraction for all 21 TICKER_REGEX symbols,
confidence boosting, dedup via Valkey mock, channel polling.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.fixture()
def adapter():
    from services.ingestion.market_data.adapters.youtube_intel import (
        YouTubeIntelAdapter,
    )

    a = YouTubeIntelAdapter()
    a._valkey = None
    return a


# ── TICKER_REGEX coverage ─────────────────────────────────────────────────────

ALL_TICKERS = [
    "RELIANCE", "TCS", "HDFCBANK", "HDFC", "INFY",
    "ICICIBANK", "ICICI", "SBIN", "BAJFINANCE", "HINDUNILVR",
    "ITC", "KOTAKBANK", "LT", "ASIANPAINT", "AXISBANK",
    "MARUTI", "SUNPHARMA", "TITAN", "WIPRO", "NTPC",
    "POWERGRID", "ULTRACEMCO", "NIFTY", "BANKNIFTY",
]


@pytest.mark.parametrize("ticker", ALL_TICKERS)
def test_ticker_regex_matches_all_tickers(adapter, ticker):
    transcript = [{"text": f"Today {ticker} showed strong buying.", "start": 0.0}]
    mentions = adapter.extract_mentions(transcript)
    assert any(m["ticker"] == ticker for m in mentions), f"{ticker} not matched"


def test_ticker_regex_does_not_match_partial(adapter):
    transcript = [{"text": "RELAN is not a ticker", "start": 0.0}]
    mentions = adapter.extract_mentions(transcript)
    assert len(mentions) == 0


# ── Confidence boosting ───────────────────────────────────────────────────────


def test_confidence_is_0_6_without_price(adapter):
    transcript = [{"text": "RELIANCE showed strength today", "start": 0.0}]
    mentions = adapter.extract_mentions(transcript)
    assert mentions[0]["confidence"] == pytest.approx(0.6)


def test_confidence_boosted_to_0_9_with_price_pattern(adapter):
    transcript = [{"text": "RELIANCE target is 3200 levels", "start": 5.0}]
    mentions = adapter.extract_mentions(transcript)
    assert mentions[0]["confidence"] == pytest.approx(0.9)


def test_multiple_tickers_in_one_segment(adapter):
    transcript = [{"text": "NIFTY and BANKNIFTY both at resistance", "start": 10.0}]
    mentions = adapter.extract_mentions(transcript)
    tickers = [m["ticker"] for m in mentions]
    assert "NIFTY" in tickers
    assert "BANKNIFTY" in tickers


# ── Dedup via Valkey ──────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_poll_skips_already_seen_video(adapter):
    mock_valkey = MagicMock()
    mock_valkey.get = MagicMock(return_value="UCHqKBFZxGqIdM0h0Qm_sXcQ_vid123")
    mock_valkey.exists = MagicMock(return_value=True)
    adapter._valkey = mock_valkey
    adapter.get_latest_video_id = AsyncMock(return_value="vid123")
    adapter.fetch_transcript = AsyncMock(return_value=[])

    mentions = await adapter.poll_all_channels()
    adapter.fetch_transcript.assert_not_called()
    assert mentions == []


@pytest.mark.asyncio
async def test_poll_marks_video_seen_after_processing(adapter):
    mock_valkey = MagicMock()
    mock_valkey.get = MagicMock(return_value=None)
    mock_valkey.exists = MagicMock(return_value=False)
    mock_valkey.setex = MagicMock()
    adapter._valkey = mock_valkey
    adapter.get_latest_video_id = AsyncMock(return_value="vid999")
    adapter.fetch_transcript = AsyncMock(
        return_value=[{"text": "NIFTY target 23000", "start": 1.0}]
    )

    await adapter.poll_all_channels()
    seen_calls = [c for c in mock_valkey.setex.call_args_list if "seen" in str(c)]
    assert len(seen_calls) > 0


# ── Transcript caching ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_fetch_transcript_returns_cached_if_available(adapter):
    import json

    cached_data = [{"text": "cached segment", "start": 0.0, "duration": 3.0}]
    mock_valkey = MagicMock()
    mock_valkey.get = MagicMock(return_value=json.dumps(cached_data))
    adapter._valkey = mock_valkey

    with patch(
        "services.ingestion.market_data.adapters.youtube_intel.YouTubeTranscriptApi"
    ) as mock_api:
        result = await adapter.fetch_transcript("testvid")

    mock_api.get_transcript.assert_not_called()
    assert result == cached_data


@pytest.mark.asyncio
async def test_fetch_transcript_calls_api_when_not_cached(adapter):
    mock_valkey = MagicMock()
    mock_valkey.get = MagicMock(return_value=None)
    mock_valkey.setex = MagicMock()
    adapter._valkey = mock_valkey

    segments = [{"text": "ET Now segment", "start": 0.0, "duration": 3.0}]
    with patch(
        "services.ingestion.market_data.adapters.youtube_intel.YouTubeTranscriptApi"
    ) as mock_api:
        mock_api.get_transcript = MagicMock(return_value=segments)
        result = await adapter.fetch_transcript("testvid2")

    assert result == segments
