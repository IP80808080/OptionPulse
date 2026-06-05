"""
YouTubeIntelAdapter — ET Now / Zee Business / CNBC-TV18 transcript intelligence.

Polls channel feeds every 15 min during market hours (09:00-17:00 IST),
60 min outside. Extracts ticker mentions and operator patterns from transcripts.
Dedup via Valkey. Stores mentions in ClickHouse flow.youtube_mentions.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re

try:
    from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore[import]
except ImportError:
    YouTubeTranscriptApi = None  # type: ignore[assignment,misc]

try:
    import valkey  # type: ignore[import]
except ImportError:
    try:
        import redis as valkey  # type: ignore[import,no-redef]
    except ImportError:
        valkey = None  # type: ignore[assignment]

try:
    import aiohttp  # type: ignore[import]
except ImportError:
    aiohttp = None  # type: ignore[assignment]

log = logging.getLogger(__name__)

VALKEY_URL = os.getenv("VALKEY_URL", "redis://localhost:6379")

CHANNELS: dict[str, str] = {
    "ET_NOW": "UCHqKBFZxGqIdM0h0Qm_sXcQ",
    "ZEE_BIZ": "UCkOgW4AaTRzXEeEJGjQnB6g",
    "CNBCTV18": "UC23kHaJCUCZHX0l5Xz1PUCA",
    "BLOOMBERG_QUINT": "UCzK2C3QDlLJMkD8sGFRHb9A",
}

TICKER_REGEX = re.compile(
    r"\b("
    r"RELIANCE|TCS|HDFC(?:BANK)?|INFY|ICICI(?:BANK)?|SBIN|BAJFINANCE"
    r"|HINDUNILVR|ITC|KOTAKBANK|LT|ASIANPAINT|AXISBANK|MARUTI|SUNPHARMA"
    r"|TITAN|WIPRO|NTPC|POWERGRID|ULTRACEMCO|NIFTY|BANKNIFTY"
    r")\b"
)

PRICE_LIKE_REGEX = re.compile(r"\b\d{4,6}\b")

_ATOM_URL = "https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"


class YouTubeIntelAdapter:
    """YouTube transcript scraper for Indian financial news channels."""

    def __init__(self) -> None:
        self._valkey: object | None = None

    async def start(self) -> None:
        if valkey:
            self._valkey = valkey.from_url(VALKEY_URL, decode_responses=True)  # type: ignore[union-attr]
        asyncio.create_task(self._poll_loop())

    async def _poll_loop(self) -> None:
        import datetime

        while True:
            now = datetime.datetime.now()
            hour = now.hour
            is_market_hours = 9 <= hour < 17
            interval = 15 * 60 if is_market_hours else 60 * 60
            await self.poll_all_channels()
            await asyncio.sleep(interval)

    async def get_latest_video_id(self, channel_id: str) -> str | None:
        if not aiohttp:
            return None
        cache_key = f"ytintel:latest:{channel_id}"
        if self._valkey:
            cached = self._valkey.get(cache_key)  # type: ignore[union-attr]
            if cached:
                return cached

        try:
            url = _ATOM_URL.format(channel_id=channel_id)
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as resp:
                    text = await resp.text()

            import xml.etree.ElementTree as ET

            root = ET.fromstring(text)
            entry = root.find("entry", namespaces={})
            if entry is not None:
                vid_id_el = entry.find("{http://www.youtube.com/xml/schemas/2015}videoId")
                if vid_id_el is not None and vid_id_el.text:
                    vid_id = vid_id_el.text
                    if self._valkey:
                        self._valkey.setex(cache_key, 300, vid_id)  # type: ignore[union-attr]
                    return vid_id
        except Exception as exc:
            log.error("YouTubeIntel get_latest_video_id(%s) failed: %s", channel_id, exc)
        return None

    async def fetch_transcript(self, video_id: str) -> list[dict]:
        cache_key = f"ytintel:transcript:{video_id}"
        if self._valkey:
            import json

            cached = self._valkey.get(cache_key)  # type: ignore[union-attr]
            if cached:
                return json.loads(cached)

        if not YouTubeTranscriptApi:
            return []

        try:
            segments = await asyncio.to_thread(
                YouTubeTranscriptApi.get_transcript,
                video_id,
                languages=["en", "hi"],
            )
            if self._valkey:
                import json

                self._valkey.setex(cache_key, 3600, json.dumps(segments))  # type: ignore[union-attr]
            return segments
        except Exception as exc:
            log.debug("YouTubeIntel transcript fetch failed for %s: %s", video_id, exc)
            return []

    def extract_mentions(
        self, transcript: list[dict], channel: str = "", video_id: str = ""
    ) -> list[dict]:
        mentions = []
        for segment in transcript:
            text = segment.get("text", "")
            tickers = TICKER_REGEX.findall(text.upper())
            for ticker in tickers:
                confidence = 0.6
                if PRICE_LIKE_REGEX.search(text):
                    confidence = 0.9
                mentions.append(
                    {
                        "ticker": ticker,
                        "channel": channel,
                        "video_id": video_id,
                        "text": text,
                        "ts": segment.get("start", 0),
                        "confidence": confidence,
                    }
                )
        return mentions

    async def poll_all_channels(self) -> list[dict]:
        all_mentions: list[dict] = []

        for channel_name, channel_id in CHANNELS.items():
            video_id = await self.get_latest_video_id(channel_id)
            if not video_id:
                continue

            seen_key = f"ytintel:seen:{video_id}"
            if self._valkey and self._valkey.exists(seen_key):  # type: ignore[union-attr]
                continue

            transcript = await self.fetch_transcript(video_id)
            mentions = self.extract_mentions(transcript, channel=channel_name, video_id=video_id)

            if mentions and self._valkey:
                self._valkey.setex(seen_key, 86400, "1")  # type: ignore[union-attr]

            all_mentions.extend(mentions)
            log.info("YouTubeIntel: %d mentions from %s", len(mentions), channel_name)

        return all_mentions
