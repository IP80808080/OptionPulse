"""
Market data abstraction layer.

Entry points:
  from services.ingestion.market_data import get_provider, MarketDataProvider

Application code depends only on MarketDataProvider and calls get_provider()
once at startup. The active vendor is controlled by DATA_VENDOR= in the
environment. No application code changes are required to swap vendors.

Vendor values:
  free_stack     — stacked free sources (Polygon.io free + Tradier sandbox +
                   SEC EDGAR + Alpha Vantage + replay sim). Default for dev.
  polygon_paid   — Polygon.io paid plans (real-time, dark pool on Advanced)
  databento      — Databento real-time feeds (TRF + options)
  intrinio       — Intrinio production feeds

See docs/research/FREE_MARKET_DATA_SOURCES.md for the full vendor analysis.
See ADR-0006 in docs/DECISIONS.md for the design rationale.
"""

from .base import MarketDataProvider
from .registry import get_provider

__all__ = ["MarketDataProvider", "get_provider"]
