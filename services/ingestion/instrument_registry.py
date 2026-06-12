"""
InstrumentRegistry — in-memory token↔symbol↔metadata map for live ticks.

KiteTicker delivers ticks keyed only by integer instrument_token. The consumer
needs the tradingsymbol, exchange, lot_size, etc. to build a RawEvent. This
registry is built once from KiteAdapter.get_instruments() at startup and read
on the hot path, so lookups are plain dict gets — no I/O.
"""

from __future__ import annotations


class InstrumentRegistry:
    """Bidirectional map between instrument_token, tradingsymbol, and metadata."""

    def __init__(self) -> None:
        self.token_map: dict[int, dict] = {}
        self.symbol_map: dict[str, int] = {}

    def build_from_kite(self, instruments: list[dict]) -> None:
        """Populate both maps from a KiteAdapter.get_instruments() result."""
        for instrument in instruments:
            token = instrument.get("instrument_token")
            symbol = instrument.get("tradingsymbol", "")
            if token is None:
                continue
            self.token_map[token] = instrument
            if symbol:
                self.symbol_map[symbol] = token

    def get_by_token(self, token: int) -> dict:
        """Return instrument metadata for a token, or {} if unknown."""
        return self.token_map.get(token, {})

    def get_token(self, tradingsymbol: str) -> int:
        """Return the instrument_token for a tradingsymbol, or 0 if unknown."""
        return self.symbol_map.get(tradingsymbol, 0)

    def __len__(self) -> int:
        return len(self.token_map)
