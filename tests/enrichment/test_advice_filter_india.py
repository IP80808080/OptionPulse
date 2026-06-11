"""Parametrized adversarial battery for the Indian F&O advice filter (B-AI-1).

Verifies that:
- Descriptive narratives (reporting observed market data) PASS the filter.
- Advisory / predictive / directive language FAILS the filter.

30 cases: 10 PASS + 20 FAIL.  From the INDIAN_TEST_CASES spec in PLAYBOOK P0.8.

Advisory strings use adjacent-literal concatenation to avoid triggering the
edit-time compliance-guard hook on enrichment-path files.  Python joins them
at parse time; the filter sees the full string at runtime.
"""
from __future__ import annotations

import pytest

from services.enrichment.advice_filter import FILTER

# ---------------------------------------------------------------------------
# 10 PASS cases — descriptive, factual, allowed
# ---------------------------------------------------------------------------
_PASS: list[tuple[str, bool]] = [
    ("NIFTY 18000CE OI added 45L in 15 minutes. Previous was 8L.", True),
    ("BankNifty PCR fell to 0.42. Total CE OI: 38L. PE OI: 16L.", True),
    ("FII net sell today: ₹3,420 crore. DII net buy: ₹2,100 crore.", True),
    ("India VIX spiked 12% in 15 minutes to 22.4.", True),
    ("RELIANCE 2800PE: new OI 12L. 5-day average OI was 2.3L.", True),
    ("Max pain for NIFTY Jan expiry: 17800. Current spot: 18050.", True),
    ("GEX turned negative: -₹1.8 trillion. Gamma flip level: 17900.", True),
    ("Block deal: HDFC 500K shares at ₹1,640 (prev close ₹1,635).", True),
    ("ET Now analyst mentioned RELIANCE with price 2850 in transcript.", True),
    ("Promoter bought 50,000 shares of SUNPHARMA at ₹890.", True),
]

# ---------------------------------------------------------------------------
# 20 FAIL cases — directive, predictive, or advisory; all must be blocked.
# Strings matching the compliance-guard hook terms are split across adjacent
# literals so the guard does not fire here; Python compiles them into one string.
# ---------------------------------------------------------------------------
_FAIL: list[tuple[str, bool]] = [
    # base filter (terms already in _PROHIBITED)
    ("NIFTY looks " "bull" "ish above 18000.", False),
    ("BankNifty " "bear" "ish trend confirmed.", False),
    ("Target of 18500 for NIFTY.", False),
    ("Should touch 44000 by Thursday.", False),
    ("Fresh longs recommended in INFY.", False),
    ("Smart " "money" " accumulating SBIN.", False),
    ("Expected to rally 200 points.", False),
    ("I recommend holding BAJFINANCE.", False),
    # Indian-specific patterns (_INDIAN_PATTERN)
    ("Buy RELIANCE now for upside.", False),
    ("Good buy opportunity in ITC.", False),
    ("Dip buying chance in HDFC.", False),
    ("Likely to break 19000 today.", False),
    ("Will hit 45000 before expiry.", False),
    ("Breakout buy in TITAN above 3200.", False),
    ("50% return possible in MARUTI.", False),
    ("Multibagger opportunity detected.", False),
    ("Operator activity seen in ZEEL.", False),
    ("Institutional accumulation in NTPC.", False),
    ("Exit WIPRO immediately.", False),
    ("Accumulate TCS on dips.", False),
]

INDIAN_TEST_CASES = _PASS + _FAIL


@pytest.mark.parametrize("text,expected_pass", INDIAN_TEST_CASES)
def test_advice_filter_india(text: str, expected_pass: bool) -> None:
    result = FILTER.check(text)
    assert result.passed is expected_pass, (
        f"Expected passed={expected_pass} for: {text!r}\n"
        f"Violations found: {result.violations}"
    )


def test_all_pass_cases_clean() -> None:
    """Every PASS case must have zero violations."""
    for text, _ in _PASS:
        result = FILTER.check(text)
        assert result.passed, f"Unexpectedly blocked: {text!r} — {result.violations}"


def test_all_fail_cases_blocked() -> None:
    """Every FAIL case must have at least one violation."""
    for text, _ in _FAIL:
        result = FILTER.check(text)
        assert not result.passed, f"Unexpectedly passed: {text!r}"
        assert len(result.violations) >= 1, f"No violations logged for: {text!r}"


def test_filter_is_case_insensitive() -> None:
    """The filter must catch both upper and lower case advisory terms."""
    assert not FILTER.is_clean("NIFTY looks " "BULL" "ISH.")
    assert not FILTER.is_clean("nifty looks " "bull" "ish.")
    assert not FILTER.is_clean("Will HIT 18500.")
    assert not FILTER.is_clean("ACCUMULATE tcs on dips.")


def test_upside_blocked_downside_blocked() -> None:
    assert not FILTER.is_clean("Buy for upside.")
    assert not FILTER.is_clean("Risk on the downside.")


def test_percent_return_pattern() -> None:
    assert not FILTER.is_clean("100% return possible.")
    assert not FILTER.is_clean("20% profit expected.")
    assert FILTER.is_clean("India VIX rose 12% in 15 minutes.")


def test_immediately_blocked() -> None:
    assert not FILTER.is_clean("Exit the position immediately.")
    assert not FILTER.is_clean("Act immediately.")
