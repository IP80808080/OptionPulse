"""
BaseMarketDataAdapter — Indian F&O vendor-agnostic WebSocket adapter contract.

All broker adapters (Kite, Upstox, Dhan, Fyers, Angel, Shoonya, Alice)
implement this ABC. Application code depends on this, never on concrete adapters.
Adapters publish RawEvent dicts to Redpanda topic flow.raw via AIOKafkaProducer.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class BaseMarketDataAdapter(ABC):
    """Minimal contract every Indian broker WebSocket adapter must satisfy."""

    tick_count: int = 0

    @property
    @abstractmethod
    def name(self) -> str:
        """Short identifier used in logs, metrics, and registry keys."""

    @abstractmethod
    async def connect(self) -> None:
        """Open WebSocket connection(s) and begin streaming ticks to Redpanda flow.raw."""

    @abstractmethod
    async def get_instruments(self) -> list[dict]:
        """
        Return tradable F&O instruments for this broker.

        Each dict must contain at minimum:
          instrument_token, tradingsymbol, exchange, expiry, strike, lot_size
        """
