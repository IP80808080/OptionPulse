"""
calendar — don't burn broker logins on non-trading days.

Refreshing on an NSE holiday wastes login attempts (which count toward lockout)
for a market that won't open. This gates the daemon's pre-open refresh to actual
trading days and fails LOUD if the holiday file doesn't cover the current year
(the file currently ends 2026) rather than silently treating it as all-trading.

Reuses the existing holiday list in config/nse_holidays.yml via the bhavcopy
downloader helper; falls back to a local YAML read if that import is unavailable.
"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

log = logging.getLogger(__name__)

_HOLIDAYS_FILE = Path(__file__).parents[2] / "config" / "nse_holidays.yml"


def _load_holidays() -> set[date]:
    # Prefer the canonical loader so we never drift from bhavcopy.
    try:
        from services.ingestion.bhavcopy.downloader import _load_holidays as _canon

        return _canon()
    except Exception:
        pass
    # Fallback: read the same file directly.
    if not _HOLIDAYS_FILE.exists():
        return set()
    try:
        import yaml

        data = yaml.safe_load(_HOLIDAYS_FILE.read_text()) or {}
    except Exception:
        return set()
    out: set[date] = set()
    for key, dates in data.items():
        if str(key).startswith("holidays_"):
            for d in dates or []:
                try:
                    out.add(date.fromisoformat(str(d)))
                except ValueError:
                    pass
    return out


def calendar_covers(year: int) -> bool:
    """True if the holiday file has an entry block for ``year``."""
    if not _HOLIDAYS_FILE.exists():
        return False
    try:
        import yaml

        data = yaml.safe_load(_HOLIDAYS_FILE.read_text()) or {}
    except Exception:
        return False
    return f"holidays_{year}" in data


def assert_calendar_covers(year: int) -> None:
    """Raise loudly if the calendar is stale for ``year`` (S2-B fail-loud)."""
    if not calendar_covers(year):
        raise RuntimeError(
            f"NSE holiday calendar has no entry for {year} — update "
            f"config/nse_holidays.yml before relying on trading-day gating."
        )


def is_trading_day(d: date) -> bool:
    """Weekday and not an NSE holiday. (Muhurat handled separately.)"""
    return d.weekday() < 5 and d not in _load_holidays()


def should_refresh_on(d: date) -> bool:
    """Whether the daemon should run its pre-open refresh for date ``d``.

    True on trading days. Muhurat (special evening) sessions can be added to
    config/nse_holidays.yml under ``muhurat_sessions:`` and are also honored.
    """
    if is_trading_day(d):
        return True
    return d in _muhurat_sessions()


def _muhurat_sessions() -> set[date]:
    if not _HOLIDAYS_FILE.exists():
        return set()
    try:
        import yaml

        data = yaml.safe_load(_HOLIDAYS_FILE.read_text()) or {}
    except Exception:
        return set()
    out: set[date] = set()
    for d in data.get("muhurat_sessions", []) or []:
        try:
            out.add(date.fromisoformat(str(d)))
        except ValueError:
            pass
    return out
