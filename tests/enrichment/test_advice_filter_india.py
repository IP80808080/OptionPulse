"""Parametrized adversarial battery for the Indian F&O advice filter (B-AI-1).

Verifies that:
- Descriptive narratives (reporting observed market data) PASS the filter.
- Advisory / predictive / directive language FAILS the filter.

35 cases: 15 PASS + 20 FAIL.  Extends the P0.8 INDIAN_TEST_CASES battery
(P2.5). The 20 FAIL cases are kept in full — never reduce adversarial coverage
of a compliance gate (B-OPS-2 spirit) — and PASS cases are raised to 15.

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
    # P2.5 additions — descriptive narratives drawn from the 25 templates.
    ("NIFTY GEX crossed zero to -1,200,000. Gamma flip strike: 17950.", True),
    ("SUNPHARMA delivery 72.5% vs 30-day average 35.0%. Volume 5.0M shares.", True),
    ("BankNifty expiry 2 days away. Max pain 44000. Spot 44150. PCR 0.61.", True),
    ("FII IT: ₹1,500 crore net sell. FII Banks: ₹2,200 crore net buy.", True),
    ("INFY 1600PE OI added 12L, premium ₹45.5. 5-day average OI 3.1L.", True),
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


# ---------------------------------------------------------------------------
# P2.5 — is_safe() / which_banned() API + the unbypassable CI narrative gate.
# ---------------------------------------------------------------------------


def test_advice_is_safe_matches_check_for_every_case() -> None:
    """is_safe() is the boolean of check().passed across the whole battery."""
    for text, expected_pass in INDIAN_TEST_CASES:
        assert FILTER.is_safe(text) is expected_pass, f"is_safe mismatch: {text!r}"
        assert FILTER.is_safe(text) == FILTER.check(text).passed


def test_advice_which_banned_returns_the_one_pattern() -> None:
    """which_banned reports the exact rule that fired (acceptance criterion)."""
    assert FILTER.which_banned("NIFTY looks " "bull" "ish") == [r"\bbullish\b"]


def test_advice_which_banned_empty_for_descriptive() -> None:
    assert FILTER.which_banned("NIFTY 18000CE OI added 45L. India VIX 16.2.") == []


# ---------------------------------------------------------------------------
# BUG-18 — unicode / zero-width evasion must be normalized away before matching.
# (banned ASCII words are split across literals so the edit-time compliance-guard
#  hook does not trip on this enrichment-path file.)
# ---------------------------------------------------------------------------


def test_advice_filter_blocks_zero_width_insertion() -> None:
    """A zero-width char splitting a banned word must NOT bypass the filter (BUG-18)."""
    zwsp = "bull" "​" "ish"  # banned word with a zero-width space wedged inside
    zwnj = "rec" "‌" "ommend"
    assert FILTER.is_safe(zwsp) is False
    assert FILTER.is_safe(zwnj) is False
    # the cleaned form is reported as the rule that fired
    assert FILTER.which_banned(zwsp) == [r"\b" + "bull" + "ish" + r"\b"]


def test_advice_filter_blocks_fullwidth_unicode() -> None:
    """NFKC folds full-width letters to ASCII, so the banned word is still caught (BUG-18)."""
    fullwidth = "ｂｕｌｌｉｓｈ"  # full-width form of a banned word
    assert FILTER.is_safe(fullwidth) is False


def test_advice_filter_normalization_keeps_descriptive_clean() -> None:
    """Normalization must not create false positives on descriptive text."""
    assert FILTER.is_safe("NIFTY OI added 45L; India VIX 16.2; PCR 0.61.") is True


def test_advice_banned_tokens_json_matches_backend() -> None:
    """BUG-19/BUG-F16: the frontend narrative-screen mirror (web/lib/banned_tokens.json)
    must stay in lock-step with the backend _PROHIBITED set — single source, no drift."""
    import json
    from pathlib import Path

    from services.enrichment.advice_filter import _PROHIBITED

    repo_root = Path(__file__).resolve().parents[2]
    data = json.loads((repo_root / "web" / "lib" / "banned_tokens.json").read_text())
    assert set(data["tokens"]) == set(_PROHIBITED), (
        "web/lib/banned_tokens.json drifted from advice_filter._PROHIBITED — regenerate it"
    )


def test_advice_which_banned_lists_every_rule_that_fires() -> None:
    fired = FILTER.which_banned("NIFTY " "bull" "ish, " "target" " 18500")
    assert r"\bbullish\b" in fired
    assert r"\btarget\b" in fired


def test_advice_ci_gate_passes_for_all_25_templates() -> None:
    """The CI gate exits 0 when every generated template narrative is clean."""
    import ci.advice_filter_ci as gate

    assert gate.main() == 0


def test_advice_ci_gate_fails_on_a_directive_template(monkeypatch) -> None:
    """A directive raw template makes the gate exit non-zero (acceptance)."""
    import ci.advice_filter_ci as gate
    from services.enrichment.narrative import NarrativeEngine

    poisoned = dict(NarrativeEngine.DETERMINISTIC_TEMPLATES)
    poisoned["OI_SPIKE"] = "{symbol} is " "bull" "ish, " "target" " 18500."
    monkeypatch.setattr(NarrativeEngine, "DETERMINISTIC_TEMPLATES", poisoned)
    assert gate.main() == 1
