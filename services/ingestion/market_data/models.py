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
