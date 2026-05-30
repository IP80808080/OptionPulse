"""
Interactive Brokers TWS API adapter — real-time consolidated tape.

WHY THIS IS THE BEST FREE DATA SECRET:
  An IBKR account with any balance gives free access to the TWS API, which
  provides real-time Level 1 data including the consolidated tape. The
  consolidated tape INCLUDES off-exchange (dark pool / TRF) prints —
  they appear as trades with exchange code "D" (FINRA) or "N" (NYSE TRF).
  This gives you actual price + size + timestamp for dark pool prints at $0
  ongoing cost (account minimum is ~$0 with IBKR Lite).

  The limitation vs a commercial vendor: no MPID (venue) attribution.
  You see the print but not which dark pool executed it. For the OptionPulse
  signal (large off-exchange print = institutional positioning), that's fine.

REDISTRIBUTION NOTE:
  IBKR market data is licensed for personal/internal use by account holders.
  Redistributing the raw data to paying subscribers likely requires a separate
  data redistribution agreement with IBKR. Use this adapter internally for
  signal generation; the derived signal (classified event) is your product.

SETUP:
  1. Open a free IBKR Lite account (ibkr.com) — no minimum balance
  2. Install TWS or IB Gateway locally (or in Docker)
  3. pip install ib_insync
  4. Set IBKR_HOST, IBKR_PORT, IBKR_CLIENT_ID in .env

Library: ib_insync (open source, MIT license)
  pip install ib_insync
  https://github.com/erdewit/ib_insync
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import AsyncIterator

from ..models import DarkPoolPrint, OptionChain, OptionQuote, OptionRight

log = logging.getLogger(__name__)

_IBKR_HOST = os.environ.get("IBKR_HOST", "127.0.0.1")
_IBKR_PORT = int(os.environ.get("IBKR_PORT", "7497"))   # 7497 = TWS paper, 4002 = IB Gateway paper
_IBKR_CLIENT_ID = int(os.environ.get("IBKR_CLIENT_ID", "1"))


class IBKRAdapter:
    """
    Interactive Brokers TWS adapter via ib_insync.

    Provides real-time consolidated tape (includes TRF/dark pool prints)
    and real-time options chains with greeks — free for IBKR account holders.

    Full implementation is a P1/S1.2 task. This adapter documents the
    integration path and serves as the production-ready stub.
    """

    def __init__(self) -> None:
        try:
            import ib_insync  # noqa: F401
            self._available = True
        except ImportError:
            log.warning(
                "ibkr: ib_insync not installed. "
                "Run: pip install ib_insync\n"
                "Then ensure TWS or IB Gateway is running at %s:%s",
                _IBKR_HOST, _IBKR_PORT,
            )
            self._available = False

    async def dark_pool_stream(self) -> AsyncIterator[DarkPoolPrint]:
        """
        Stream off-exchange (TRF) prints from the consolidated tape.

        Filter: trades with exchange == "D" (FINRA TRF) or conditions
        indicating off-exchange execution. Each print has is_simulated=False
        because this is real tape data.

        Implementation: P1/S1.2 — subscribe to trade ticks for watchlist
        symbols, filter by exchange code, yield DarkPoolPrint objects.
        """
        if not self._available:
            log.error("ibkr: ib_insync not available — cannot stream dark pool prints")
            return

        raise NotImplementedError(
            "IBKRAdapter.dark_pool_stream: implement in P1 (S1.2).\n"
            "Steps:\n"
            "  1. ib = IB(); await ib.connectAsync(host, port, clientId)\n"
            "  2. contract = Stock(symbol, 'SMART', 'USD')\n"
            "  3. ib.reqMktData(contract, tickType='AllLast')\n"
            "  4. Filter trade ticks: tick.exchange in ('D', 'N', 'Q') = off-exchange\n"
            "  5. Yield DarkPoolPrint(underlying, price=tick.price, size=tick.size, "
            "venue=tick.exchange, is_simulated=False)"
        )
        yield  # type: ignore[misc]

    async def option_chain(self, underlying: str) -> OptionChain:
        """
        Fetch real-time options chain via IBKR TWS.
        Free for account holders. Real-time with greeks.
        Implementation: P1/S1.2.
        """
        raise NotImplementedError(
            "IBKRAdapter.option_chain: implement in P1 (S1.2).\n"
            "Use ib.reqSecDefOptParams() for chain structure, "
            "then ib.reqMktData() per contract for greeks."
        )
