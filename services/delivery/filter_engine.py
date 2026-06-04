"""
FilterEngine — matches an EnrichedEvent against a list of AlertFilters.

Each filter applies all criteria as AND conditions. An empty criterion
set (tickers=[], classifications=[], etc.) is a pass-all for that field.
Returns one AlertMatch per filter that passes; an event may match many.
"""

from __future__ import annotations

import logging

from .models import AlertFilter, AlertMatch

log = logging.getLogger(__name__)


def _passes(f: AlertFilter, event: dict) -> bool:
    if f.tickers and event.get("underlying", "").upper() not in f.tickers:
        return False
    if f.classifications and event.get("classification", "") not in f.classifications:
        return False
    if f.sides and event.get("side", "") not in f.sides:
        return False
    if event.get("premium_usd", 0.0) < f.min_premium_usd:
        return False
    if f.zero_dte_only and not event.get("zero_dte", False):
        return False
    return True


class FilterEngine:
    def __init__(self, filters: list[AlertFilter]) -> None:
        self._filters = filters
        log.info("filter-engine loaded  filters=%d", len(filters))
        for f in filters:
            log.info(
                "  filter id=%-20s  tickers=%s  class=%s  min_prem=$%.0f  0dte=%s",
                f.filter_id,
                sorted(f.tickers) or "*",
                sorted(f.classifications) or "*",
                f.min_premium_usd,
                f.zero_dte_only,
            )

    def match(self, event: dict) -> list[AlertMatch]:
        matches = []
        for f in self._filters:
            try:
                if _passes(f, event):
                    matches.append(AlertMatch(filter_id=f.filter_id, label=f.label, event=event))
            except Exception as exc:
                log.warning("filter %s evaluation error: %s", f.filter_id, exc)
        return matches

    @property
    def filters(self) -> list[AlertFilter]:
        return list(self._filters)
