"""
Vendor registry and provider factory.

This is the SINGLE SWAP POINT for the entire market data integration layer.
Application code calls get_provider() exactly once at startup and stores
the result. No other file in the application imports a concrete adapter.

To swap vendors: change DATA_VENDOR= in the environment. Done.
"""

from __future__ import annotations

import logging

from .base import MarketDataProvider
from .config import active_vendor

log = logging.getLogger(__name__)

_instance: MarketDataProvider | None = None


def get_provider(*, force_new: bool = False) -> MarketDataProvider:
    """
    Return the active MarketDataProvider.

    Lazy-constructs and caches the instance. Pass force_new=True in tests
    to force re-instantiation (e.g. after patching env vars).

    Raises ValueError if DATA_VENDOR is not a known value.
    """
    global _instance
    if _instance is not None and not force_new:
        return _instance

    vendor = active_vendor()
    log.info("market_data: activating vendor=%s", vendor)

    if vendor == "free_stack":
        from .free_stack import FreeStackProvider
        _instance = FreeStackProvider()

    elif vendor == "polygon_paid":
        from .adapters.polygon import PolygonPaidProvider
        _instance = PolygonPaidProvider()

    elif vendor == "databento":
        from .adapters.databento_adapter import DatabentoProvider
        _instance = DatabentoProvider()

    elif vendor == "intrinio":
        from .adapters.intrinio_adapter import IntrinioProvider
        _instance = IntrinioProvider()

    else:
        # active_vendor() already validated; this branch is unreachable
        raise ValueError(f"Unhandled DATA_VENDOR: {vendor!r}")

    log.info(
        "market_data: vendor=%s realtime=%s delay=%ds",
        _instance.vendor_name,
        _instance.is_realtime,
        _instance.data_delay_seconds,
    )
    return _instance
