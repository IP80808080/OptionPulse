"""
Indian F&O market data adapters.

Entry point:
  from services.ingestion.market_data import MultiProviderRegistry, BaseMarketDataAdapter

Register all 7 broker adapters via MultiProviderRegistry, call start_all() to
begin streaming ticks to Redpanda flow.raw. Use NSEHiddenAdapter for pull-based
option chain, VIX, FII/DII, and PCR data.
"""

from .base import BaseMarketDataAdapter
from .registry import MultiProviderRegistry

__all__ = ["BaseMarketDataAdapter", "MultiProviderRegistry"]
