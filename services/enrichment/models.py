"""
EnrichedEvent — the canonical output of the enrichment pipeline.

Extends the classifier's FlowEvent (all fields pass through) with four
context columns added in S2.1:

  iv_percentile     — 0-day options chain IV percentile (0–100); 0.0 if
                      the chain is too sparse to compute.
  days_to_earnings  — calendar days to the underlying's next earnings
                      report; None if not found in the calendar.
  form4_buys_30d    — insider purchase transactions (Form 4 type 'P')
                      filed against this ticker in the rolling 30-day
                      window maintained by the enricher background task.
  form4_sells_30d   — insider sale transactions (Form 4 type 'S') in
                      the same window.

Fields still empty at this stage (filled downstream):
  narrative         — "" until S2.2 (AI narrative service)
  open_close        — "unknown" until we add OI-delta tracking
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass


@dataclass
class EnrichedEvent:
    # ── FlowEvent pass-through ─────────────────────────────────────────────────
    id: str
    ts: str
    underlying: str
    expiry: str
    zero_dte: bool
    strike: float
    right: str            # "call" | "put"
    contracts: int
    premium_usd: float
    classification: str   # "sweep" | "block" | "single"
    side: str             # "bid" | "ask" | "mid"
    side_confidence: float
    open_close: str       # "unknown" until OI-delta enrichment
    iv_percentile: float  # filled in here; 0.0 = insufficient chain data
    narrative: str        # "" until S2.2
    is_simulated: bool

    # ── Enrichment additions ───────────────────────────────────────────────────
    days_to_earnings: int | None   # None = no upcoming earnings found
    form4_buys_30d: int            # insider purchases past 30 days
    form4_sells_30d: int           # insider sales past 30 days

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)
