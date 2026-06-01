"""
NarrativeService — descriptive-only narrative generation.

Implements B-AI-1 (descriptive, never directive), B-AI-2 (non-blocking),
and B-AI-3 (generated from real event fields, no fabricated numbers).

Backend is selected by the NARRATIVE_BACKEND env var:
  stub   (default) — deterministic template; zero latency; no external deps
  ollama            — local Ollama HTTP API with a B-AI-1-enforcing system prompt

Both backends fall through to the stub on any error or timeout, so an
enriched event always ships — never held waiting on the LLM (B-AI-2).

S2.3 adds the deterministic advice_filter on top of this output.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import TYPE_CHECKING

from .advice_filter import FILTER

if TYPE_CHECKING:
    from .models import EnrichedEvent

log = logging.getLogger(__name__)

# B-AI-1: explicit prohibition on all predictive / advisory language
_SYSTEM_PROMPT = (
    "You are a financial data reporter describing US options flow events. "
    "Use only factual, past-tense, third-person language. Report exactly what "
    "occurred: the contract type, trade size, premium paid, and any enrichment "
    "context provided. "
    "Never use these words or phrases: bullish, bearish, smart money, target, "
    "should, could mean, suggests, indicates, signals, predicts, expects, "
    "or any other predictive or advisory language. "
    "Do not interpret, forecast, or offer opinion. Two sentences maximum."
)


def _stub_narrative(event: "EnrichedEvent") -> str:
    """Deterministic template narrative — B-AI-1/B-AI-3 compliant, zero latency."""
    iv_ctx = (
        f" IV was at the {event.iv_percentile:.0f}th percentile."
        if event.iv_percentile > 0
        else ""
    )
    earnings_ctx = (
        f" Earnings were {event.days_to_earnings} day(s) away."
        if event.days_to_earnings is not None and event.days_to_earnings <= 14
        else ""
    )
    return (
        f"A {event.classification} of {event.contracts:,} {event.underlying} "
        f"{event.expiry} ${event.strike:.0f} {event.right}s traded at the "
        f"{event.side} for ${event.premium_usd:,.0f} in total premium."
        f"{iv_ctx}{earnings_ctx}"
    )


async def _call_ollama(url: str, payload: dict) -> str | None:
    """Raw Ollama /api/chat call; returns content string or None on any failure."""
    try:
        import aiohttp  # optional dep; not required in stub mode
    except ImportError:
        log.debug("narrative: aiohttp not installed — stub only")
        return None

    async with aiohttp.ClientSession() as session:
        async with session.post(f"{url}/api/chat", json=payload) as resp:
            if resp.status != 200:
                log.warning("narrative: ollama HTTP %d", resp.status)
                return None
            data = await resp.json()
            return data.get("message", {}).get("content", "").strip() or None


class NarrativeService:
    """Generates a descriptive-only narrative string for an EnrichedEvent."""

    def __init__(self) -> None:
        self._backend = os.environ.get("NARRATIVE_BACKEND", "stub").lower()
        self._ollama_url = os.environ.get("OLLAMA_URL", "http://localhost:11434")
        self._ollama_model = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")
        self._timeout = float(os.environ.get("NARRATIVE_TIMEOUT_S", "5.0"))

    async def generate(self, event: "EnrichedEvent") -> str:
        """Return a narrative string; returns stub on any failure (B-AI-2)."""
        if self._backend == "ollama":
            return await self._ollama_generate(event)
        return _stub_narrative(event)

    async def _ollama_generate(self, event: "EnrichedEvent") -> str:
        payload = {
            "model": self._ollama_model,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "Describe this options flow event:\n"
                        + json.dumps(
                            {
                                "underlying": event.underlying,
                                "expiry": event.expiry,
                                "strike": event.strike,
                                "right": event.right,
                                "contracts": event.contracts,
                                "premium_usd": event.premium_usd,
                                "classification": event.classification,
                                "side": event.side,
                                "iv_percentile": event.iv_percentile,
                                "days_to_earnings": event.days_to_earnings,
                                "form4_buys_30d": event.form4_buys_30d,
                                "form4_sells_30d": event.form4_sells_30d,
                            }
                        )
                    ),
                },
            ],
            "stream": False,
        }

        try:
            text = await asyncio.wait_for(
                _call_ollama(self._ollama_url, payload),
                timeout=self._timeout,
            )
            if text:
                result = FILTER.check(text)
                if result.passed:
                    log.debug("narrative: ollama generated %d chars", len(text))
                    return text
                log.warning(
                    "narrative: B-AI-1 violation in LLM output %s — stub",
                    result.violations,
                )
        except asyncio.TimeoutError:
            log.warning("narrative: ollama timeout (%.1fs) — stub", self._timeout)
        except Exception as exc:
            log.warning("narrative: ollama error (%s) — stub", exc)

        return _stub_narrative(event)
