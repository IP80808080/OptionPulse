"""
Selects the 'flow of the day' from a batch of option chains.

Scoring (multiplicative boosts applied to base notional value):
  - Base:                notional = premium × volume × 100
  - Vol/OI ratio ≥ 3.0 → ×1.5  (unusual relative to open interest)
  - IV percentile ≥ 80  → ×1.2  (elevated implied vol environment)
  - Earnings in 0–7 days→ ×1.3  (event-driven context)

Minimum quality filters (all must pass):
  - volume        ≥ 100 contracts
  - premium       ≥ $0.10 per contract  (excludes penny options)
  - notional      ≥ $50,000
  - DTE           ≥ 1 day              (excludes 0DTE — too noisy for daily digest)
"""

from __future__ import annotations

import logging
from datetime import date

from services.ingestion.market_data.models import OptionChain

from .models import DarkPoolContext, EnrichmentContext, FlowEvent, FlowOfDay

log = logging.getLogger(__name__)

_MIN_VOLUME = 100
_MIN_NOTIONAL = 50_000.0
_MIN_PREMIUM = 0.10
_HIGH_OI_RATIO = 3.0
_HIGH_IV_PERCENTILE = 80.0
_EARNINGS_WINDOW_DAYS = 7


def _score(event: FlowEvent, enrichment: EnrichmentContext) -> float:
    multiplier = 1.0

    if event.open_interest > 0 and event.volume / event.open_interest >= _HIGH_OI_RATIO:
        multiplier *= 1.5

    if enrichment.iv_percentile is not None and enrichment.iv_percentile >= _HIGH_IV_PERCENTILE:
        multiplier *= 1.2

    if (
        enrichment.earnings_days is not None
        and 0 <= enrichment.earnings_days <= _EARNINGS_WINDOW_DAYS
    ):
        multiplier *= 1.3

    return event.notional * multiplier


def select_flow_of_day(
    chains: dict[str, OptionChain],
    iv_percentiles: dict[str, float | None],
    earnings_lookup: dict[str, int | None],   # ticker → days to next earnings
    dark_pool_summary: dict[str, DarkPoolContext],
    put_call_ratio: float | None,
    vix: float | None,
    today: date,
) -> FlowOfDay | None:
    """
    Evaluate all option chains and return the highest-scoring FlowOfDay, or
    None if no candidate passes the minimum quality filters.
    """
    candidates: list[tuple[float, FlowEvent, EnrichmentContext, DarkPoolContext | None]] = []

    for ticker, chain in chains.items():
        ivp = iv_percentiles.get(ticker)
        earnings_days = earnings_lookup.get(ticker)
        dp = dark_pool_summary.get(ticker)

        enrichment = EnrichmentContext(
            iv_percentile=ivp,
            earnings_days=earnings_days,
            put_call_ratio=put_call_ratio,
            vix=vix,
        )

        for quote in chain.quotes:
            dte = (quote.expiry - today).days
            if dte <= 0:
                continue
            if quote.volume < _MIN_VOLUME:
                continue
            if quote.last < _MIN_PREMIUM:
                continue

            notional = quote.last * quote.volume * 100
            if notional < _MIN_NOTIONAL:
                continue

            event = FlowEvent(
                ticker=ticker,
                right=quote.right,
                strike=quote.strike,
                expiry=quote.expiry,
                premium=quote.last,
                volume=quote.volume,
                open_interest=quote.open_interest,
                iv=quote.implied_volatility,
                notional=notional,
            )
            s = _score(event, enrichment)
            candidates.append((s, event, enrichment, dp))

    if not candidates:
        log.info("scorer: no candidates passed quality filters across %d chains", len(chains))
        return None

    candidates.sort(key=lambda x: x[0], reverse=True)
    best_score, best_event, best_enrichment, best_dp = candidates[0]

    log.info(
        "scorer: selected %s %s $%g exp %s — score=%.0f notional=$%.0f",
        best_event.ticker,
        best_event.right.value,
        best_event.strike,
        best_event.expiry,
        best_score,
        best_event.notional,
    )

    return FlowOfDay(
        event=best_event,
        dark_pool=best_dp,
        enrichment=best_enrichment,
        score=best_score,
        as_of=today,
    )
