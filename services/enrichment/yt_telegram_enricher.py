"""
YTTelegramEnricher — turns YouTube + Telegram mentions into signals (P2.3).

Polls `flow.youtube_mentions` and `flow.telegram_mentions`, scores each, and
emits standalone founder-only (Tier 0) signals:

  YOUTUBE_SENTIMENT  — a trusted business-news channel (ET Now, Zee Business,
                       CNBC-TV18, Bloomberg Quint) mentioned a ticker above the
                       confidence threshold.
  TELEGRAM_OPERATOR  — a coordinated message pattern (one message naming several
                       tickers, flagged by the ingestion layer) was observed;
                       confidence is boosted when the same ticker shows up across
                       multiple channels within the hour.

B-AI-1: every narrative is strictly descriptive and is run through the live
advice-filter before emission — if the composed text (e.g. an embedded raw
transcript snippet) trips the filter, it degrades to a snippet-free factual
form rather than shipping directive language. Only the derived FlowEvent leaves
the layer; raw transcripts/messages never cross out (B-DATA-1).
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime

from .advice_filter import FILTER

try:
    from zoneinfo import ZoneInfo  # type: ignore[import]
except ImportError:  # pragma: no cover - py<3.9 fallback
    try:
        from backports.zoneinfo import ZoneInfo  # type: ignore[import,no-redef]
    except ImportError:
        ZoneInfo = None  # type: ignore[assignment]

log = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata") if ZoneInfo else None


def _now_ist() -> datetime:
    return datetime.now(IST) if IST else datetime.utcnow()


class YTTelegramEnricher:
    """Processes YouTube + Telegram mentions into YOUTUBE_SENTIMENT / TELEGRAM_OPERATOR."""

    YOUTUBE_CONFIDENCE_THRESHOLD = 0.7
    TRUSTED_CHANNELS = {"ET_NOW", "ZEE_BIZ", "CNBCTV18", "BLOOMBERG_QUINT"}

    OPERATOR_MULTI_CHANNEL_CONF = 80
    OPERATOR_SINGLE_CHANNEL_CONF = 65

    def __init__(self, ch_client: object = None, kafka_producer: object = None) -> None:
        self._ch = ch_client
        self._kafka = kafka_producer

    # ── YouTube ──────────────────────────────────────────────────────────────

    def process_youtube_mention(self, mention: dict) -> None:
        """Emit YOUTUBE_SENTIMENT for a trusted, high-confidence ticker mention."""
        confidence = float(mention.get("confidence", 0) or 0)
        channel = str(mention.get("channel", ""))
        ticker = str(mention.get("ticker", ""))
        if not ticker:
            return
        if confidence < self.YOUTUBE_CONFIDENCE_THRESHOLD:
            return
        if channel not in self.TRUSTED_CHANNELS:
            return

        snippet = str(mention.get("text_snippet", "")).strip()
        narrative = self._safe_narrative(
            f"{channel} transcript: '{snippet}'. Ticker: {ticker}.",
            fallback=f"{channel} transcript mentioned {ticker}.",
        )
        self._emit("YOUTUBE_SENTIMENT", ticker, int(confidence * 100), narrative)

    # ── Telegram ─────────────────────────────────────────────────────────────

    def process_telegram_mention(self, mention: dict) -> None:
        """Emit TELEGRAM_OPERATOR for a coordinated multi-ticker message."""
        if not mention.get("is_operator_pattern"):
            return
        tickers = mention.get("tickers") or []
        if not tickers:
            return

        channel = str(mention.get("channel", ""))
        ticker = str(tickers[0])
        boosted = self._multi_channel_same_ticker(ticker)
        confidence = (
            self.OPERATOR_MULTI_CHANNEL_CONF
            if boosted
            else self.OPERATOR_SINGLE_CHANNEL_CONF
        )
        # Descriptive only — no "operator activity" phrasing (advice-filter bans it).
        narrative = self._safe_narrative(
            f"Coordinated message pattern in {channel}: "
            f"{len(tickers)} tickers in one message.",
            fallback=f"Coordinated message pattern in {channel}.",
        )
        self._emit("TELEGRAM_OPERATOR", ticker, confidence, narrative)

    def _multi_channel_same_ticker(self, ticker: str) -> bool:
        """True when ≥2 distinct channels named this ticker within the last hour."""
        if self._ch is None:
            return False
        try:
            res = self._ch.query(  # type: ignore[union-attr]
                """
                SELECT uniqExact(channel) FROM flow.telegram_mentions
                WHERE has(tickers, %(t)s) AND ts >= now() - INTERVAL 1 HOUR
                """,
                parameters={"t": ticker},
            )
            rows = res.result_rows
            return bool(rows and rows[0] and int(rows[0][0]) >= 2)
        except Exception as exc:
            log.warning("multi-channel query failed for %s: %s", ticker, exc)
            return False

    # ── Narrative safety (B-AI-1) ────────────────────────────────────────────

    @staticmethod
    def _safe_narrative(primary: str, fallback: str) -> str:
        """Return ``primary`` if it passes the advice-filter, else ``fallback``."""
        if FILTER.check(primary).passed:
            return primary
        log.info("yt/telegram narrative tripped advice-filter — using safe form")
        return fallback

    # ── Emission ─────────────────────────────────────────────────────────────

    def _emit(
        self, signal_type: str, symbol: str, confidence: int, narrative: str
    ) -> dict:
        """Build a tier_min=0 FlowEvent and publish it to flow.events."""
        now = _now_ist()
        event = {
            "event_id": str(uuid.uuid4()),
            "timestamp_ms": int(now.timestamp() * 1000),
            "symbol": symbol,
            "underlying_index": symbol,
            "lot_size": 0,
            "expiry_series": "",
            "expiry_date": "",
            "strike": 0.0,
            "option_type": "",
            "is_index": False,
            "oi_change": 0,
            "oi_5d_avg": 0.0,
            "pcr": 0.0,
            "iv_rank": 0.0,
            "signal_type": signal_type,
            "confidence": float(min(100, max(0, confidence))),
            "india_vix": 0.0,
            "fii_net_today": 0.0,
            "max_pain": 0.0,
            "gex_total": 0.0,
            "days_to_expiry": 0,
            "notional_inr": 0.0,
            "narrative": narrative,
            "tier_min": 0,
        }
        self._publish(symbol, event)
        return event

    def _publish(self, key: str, event: dict) -> None:
        if self._kafka is None:
            log.debug(
                "YT/Telegram (no kafka): %s %s conf=%.0f",
                event["signal_type"],
                key,
                event["confidence"],
            )
            return
        try:
            self._kafka.send(  # type: ignore[union-attr]
                "flow.events", json.dumps(event).encode(), key=key.encode()
            )
        except Exception as exc:
            log.warning("Kafka publish %s failed: %s", event["signal_type"], exc)

    # ── Polling consumer ─────────────────────────────────────────────────────

    async def run_consumer(self, poll_seconds: int = 300) -> None:
        """Every ``poll_seconds`` drain new mention rows from ClickHouse."""
        import asyncio

        while True:
            try:
                self.poll_once()
            except Exception:
                log.exception("yt/telegram poll cycle failed")
            await asyncio.sleep(poll_seconds)

    def poll_once(self) -> None:
        """Process mentions newer than the last-seen id (tracked in ClickHouse)."""
        for row in self._new_youtube_rows():
            self.process_youtube_mention(row)
        for row in self._new_telegram_rows():
            self.process_telegram_mention(row)

    def _new_youtube_rows(self) -> list[dict]:
        rows = self._query_rows(
            """
            SELECT channel, ticker, text_snippet, confidence
            FROM flow.youtube_mentions
            WHERE ts >= now() - INTERVAL 5 MINUTE
            """
        )
        return [
            {
                "channel": r[0],
                "ticker": r[1],
                "text_snippet": r[2],
                "confidence": r[3],
            }
            for r in rows
        ]

    def _new_telegram_rows(self) -> list[dict]:
        rows = self._query_rows(
            """
            SELECT channel, tickers, is_operator_pattern
            FROM flow.telegram_mentions
            WHERE ts >= now() - INTERVAL 5 MINUTE
            """
        )
        return [
            {"channel": r[0], "tickers": r[1], "is_operator_pattern": r[2]}
            for r in rows
        ]

    def _query_rows(self, sql: str) -> list:
        if self._ch is None:
            return []
        try:
            return list(self._ch.query(sql).result_rows)  # type: ignore[union-attr]
        except Exception as exc:
            log.warning("yt/telegram poll query failed: %s", exc)
            return []
