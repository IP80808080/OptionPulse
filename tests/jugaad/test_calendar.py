"""calendar — trading-day gate + fail-loud on a stale calendar."""

from __future__ import annotations

from datetime import date

import pytest

from services.jugaad import calendar as cal


def test_weekend_is_not_trading():
    assert cal.is_trading_day(date(2026, 6, 20)) is False  # Saturday
    assert cal.is_trading_day(date(2026, 6, 21)) is False  # Sunday


def test_ordinary_weekday_is_trading():
    assert cal.is_trading_day(date(2026, 6, 17)) is True  # Wednesday, no holiday


def test_known_holiday_not_trading():
    holidays = cal._load_holidays()
    if not holidays:
        pytest.skip("no holiday file loaded in this environment")
    sample = next(iter(holidays))
    assert cal.is_trading_day(sample) is False


def test_calendar_covers_current_year():
    assert cal.calendar_covers(2026) is True


def test_assert_calendar_fail_loud_on_missing_year():
    with pytest.raises(RuntimeError):
        cal.assert_calendar_covers(2099)


def test_should_refresh_on_trading_day():
    assert cal.should_refresh_on(date(2026, 6, 17)) is True
    assert cal.should_refresh_on(date(2026, 6, 20)) is False
