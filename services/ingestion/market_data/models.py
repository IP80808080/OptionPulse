"""
Shared data models for the market data abstraction layer.

All vendor adapters return these types. Application code never sees
vendor-specific response shapes — they are transformed at the adapter boundary.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum


class OptionRight(str, Enum):
    CALL = "call"
    PUT = "put"


class TradeClassification(str, Enum):
    SWEEP = "sweep"
    BLOCK = "block"
    SINGLE = "single"


@dataclass
class OptionQuote:
    underlying: str
    expiry: date
    strike: float
    right: OptionRight
    bid: float
    ask: float
    last: float
    volume: int
    open_interest: int
    implied_volatility: float   # 0.0–∞ (annualized, e.g. 0.35 = 35%)
    ts: datetime


@dataclass
class OptionChain:
    underlying: str
    spot_price: float
    ts: datetime
    quotes: list[OptionQuote] = field(default_factory=list)


@dataclass
class DarkPoolPrint:
    underlying: str
    price: float
    size: int               # shares
    ts: datetime
    venue: str = "unknown"  # MPID or inferred venue; "unknown" = not attributable
    is_simulated: bool = False  # True = replay/synthetic; must be False in production


@dataclass
class Form4Filing:
    issuer_ticker: str
    insider_name: str
    transaction_type: str       # P=purchase, S=sale, A=award, D=disposition, etc.
    shares: int
    price_per_share: float | None
    transaction_date: date
    filed_at: datetime
    accession_number: str       # EDGAR accession number — unique filing ID


@dataclass
class EarningsEvent:
    ticker: str
    report_date: date
    time_of_day: str            # "before_market" | "after_market" | "unknown"
    eps_estimate: float | None = None
    fiscal_quarter: str | None = None   # e.g. "Q1 2026"


# ── Enrichment context models (added: enhanced free stack) ────────────────────

@dataclass
class PutCallRatio:
    """CBOE daily put/call ratios — market-wide sentiment gauge."""
    equity_ratio: float         # equity-only put/call (most watched)
    index_ratio: float          # index put/call
    total_ratio: float          # combined
    as_of: date


@dataclass
class ShortInterest:
    """FINRA bi-monthly short interest report per ticker."""
    underlying: str
    short_interest: int         # shares short
    avg_daily_volume: int
    days_to_cover: float        # short_interest / avg_daily_volume
    settlement_date: date


@dataclass
class OffExchangeVolume:
    """FINRA ATS Transparency weekly off-exchange volume per ticker."""
    underlying: str
    total_shares: int           # total off-exchange shares for the week
    ats_count: int              # number of ATSs (dark pools) that traded this stock
    week_ending: date


@dataclass
class InstitutionalHolding:
    """SEC 13F — quarterly institutional position filing."""
    underlying: str
    institution_name: str
    shares_held: int
    market_value_usd: int
    pct_change: float | None    # quarter-over-quarter change in position
    period_of_report: date
    cik: str                    # SEC CIK of the filing institution


@dataclass
class CongressionalTrade:
    """House/Senate financial disclosure — member stock trade."""
    member_name: str
    chamber: str                # "senate" | "house"
    ticker: str
    transaction_type: str       # "purchase" | "sale"
    amount_range: str           # e.g. "$15,001 - $50,000" (disclosures use ranges)
    transaction_date: date
    disclosure_date: date


@dataclass
class MacroSnapshot:
    """FRED macro indicators snapshot — context for 0DTE and options pricing."""
    risk_free_rate: float       # 3-month T-bill yield (annualized %)
    ten_year_yield: float       # 10Y treasury yield
    vix_close: float            # previous close VIX
    as_of: date


@dataclass
class NewsItem:
    """Financial news headline — for narrative enrichment correlation."""
    headline: str
    tickers: list[str]
    source: str
    url: str
    published_at: datetime
    sentiment: str = "unknown"  # "positive" | "negative" | "neutral" | "unknown"
