"""
Data models for the flow-of-the-day newsletter.

FlowOfDay is the top-level value assembled by scorer.py and consumed by
formatter.py.  It carries the selected option event, optional dark-pool
context for the same ticker, enrichment (IV percentile, earnings proximity,
macro), and the score that caused it to be selected.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from services.ingestion.market_data.models import OptionRight


@dataclass
class FlowEvent:
    """A notable options print from the session."""
    ticker: str
    right: OptionRight
    strike: float
    expiry: date
    premium: float      # last traded price per contract
    volume: int
    open_interest: int
    iv: float           # annualized implied volatility (e.g. 0.35 = 35 %)
    notional: float     # premium × volume × 100  (estimated total premium)


@dataclass
class DarkPoolContext:
    """Off-exchange summary for the same ticker during the session."""
    total_prints: int
    total_notional: float   # Σ(price × size) across prints
    is_simulated: bool      # True = replay data; do NOT surface in production emails


@dataclass
class EnrichmentContext:
    iv_percentile: float | None         # 0–100; None if insufficient chain data
    earnings_days: int | None           # calendar days to next earnings; None = none found
    put_call_ratio: float | None        # CBOE equity-only P/C ratio
    vix: float | None                   # prior-session VIX close


@dataclass
class FlowOfDay:
    """The selected flow event for one newsletter edition."""
    event: FlowEvent
    dark_pool: DarkPoolContext | None   # None when no dark-pool data for ticker
    enrichment: EnrichmentContext
    score: float
    as_of: date
    data_delay_seconds: int = 900       # always 900 for free_stack (15-min delay)
