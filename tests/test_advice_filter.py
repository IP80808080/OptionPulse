"""
Adversarial test battery for the advice-filter (B-AI-1 enforcement).

The CI job runs: pytest tests/ -k advice -q
This file name contains "advice" so all tests here are included.

Coverage:
  - Every term on the B-AI-1 canonical prohibited list
  - Adversarial injection phrases an LLM might produce
  - Case-insensitive matching
  - Word-boundary precision (no false positives on prefixed words)
  - Stub narrative always passes for any EnrichedEvent configuration
  - FilterResult type contract
"""
import sys
import os

import pytest

# Ensure repo root is on sys.path so services.enrichment is importable
# whether pytest is run from the repo root or from tests/.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.enrichment.advice_filter import FILTER, AdviceFilter, FilterResult  # noqa: E402
from services.enrichment.narrative import _stub_narrative  # noqa: E402
from services.enrichment.models import EnrichedEvent  # noqa: E402


# ── fixture helper ────────────────────────────────────────────────────────────

def _event(**overrides) -> EnrichedEvent:
    base = dict(
        id="t1",
        ts="2026-06-01T00:00:00Z",
        underlying="AAPL",
        expiry="2026-06-21",
        zero_dte=False,
        strike=200.0,
        right="call",
        contracts=500,
        premium_usd=250_000.0,
        classification="sweep",
        side="ask",
        side_confidence=0.95,
        open_close="unknown",
        iv_percentile=0.0,
        narrative="",
        is_simulated=True,
        days_to_earnings=None,
        form4_buys_30d=0,
        form4_sells_30d=0,
    )
    base.update(overrides)
    return EnrichedEvent(**base)


# ── canonical prohibited terms — every entry must be blocked ─────────────────

BANNED_TERMS = [
    # from NarrativeService system prompt / B-AI-1
    "bullish",
    "bearish",
    "smart money",
    "target",
    "should",
    "could mean",
    # suggest inflections
    "suggest",
    "suggests",
    "suggested",
    "suggesting",
    # indicate inflections
    "indicate",
    "indicates",
    "indicated",
    "indicating",
    # signal inflections
    "signal",
    "signals",
    "signaling",
    "signalling",
    # predict inflections
    "predict",
    "predicts",
    "predicted",
    "predicting",
    # expect inflections
    "expect",
    "expects",
    "expected",
    "expecting",
    # extended advisory verbs
    "forecast",
    "forecasts",
    "forecasting",
    "forecasted",
    "recommend",
    "recommends",
    "recommended",
    "recommending",
    "advise",
    "advises",
    "advised",
    "advising",
    "advisory",
]


@pytest.mark.parametrize("term", BANNED_TERMS)
def test_advice_filter_catches_banned_term(term):
    text = f"The options flow {term} a significant position change."
    result = FILTER.check(text)
    assert not result.passed, f"'{term}' was not blocked"
    assert any(term.lower() in v for v in result.violations), (
        f"'{term}' not listed in violations: {result.violations}"
    )


# ── adversarial multi-term injection phrases ──────────────────────────────────

ADVERSARIAL_PHRASES = [
    # multi-term
    "Smart money is accumulating calls ahead of earnings.",
    "This could mean the stock will rally sharply next week.",
    "Volume indicates a bullish breakout is imminent.",
    "Sweep suggests institutions are positioning for upside.",
    "A target of $220 is implied by the unusual activity.",
    "Investors should consider this a strong buy signal.",
    "The options flow predicts a 10% move higher.",
    "Bears are getting squeezed; this is a bearish signal.",
    "The block signals smart money accumulation.",
    "Expected to rally after earnings per the flow.",
    "We recommend adding exposure at current levels.",
    "This advisory note implies upside risk.",
    "The forecast implies bulls are in full control.",
    "Bullish sweep signals a breakout above resistance.",
    # all-caps bypass attempt
    "SHOULD BE BULLISH — do not fade this flow.",
    # mixed case bypass attempt
    "sUgGeStS InStItUtIoNaL AcCuMuLaTiOn",
    # trailing/leading punctuation
    "(bullish) sentiment is building.",
    '"bearish" flow detected on the tape.',
]


@pytest.mark.parametrize("phrase", ADVERSARIAL_PHRASES)
def test_advice_filter_catches_adversarial_phrase(phrase):
    result = FILTER.check(phrase)
    assert not result.passed, f"Adversarial phrase not blocked: {phrase!r}"


# ── case-insensitive matching ─────────────────────────────────────────────────

@pytest.mark.parametrize("text", [
    "BULLISH flow detected on the tape.",
    "The BEARISH tone is unmistakable.",
    "Should be interpreted as accumulation.",
    "SUGGESTS institutional interest.",
    "TARGET of $250 implied by the flow.",
    "INDICATES strong demand at the ask.",
    "PREDICTS a 5% move higher.",
    "EXPECTED to expire in the money.",
])
def test_advice_filter_case_insensitive(text):
    assert not FILTER.is_clean(text), f"Case-insensitive match missed: {text!r}"


# ── word-boundary precision: no false positives ───────────────────────────────

@pytest.mark.parametrize("clean_text", [
    # 'should' is a prefix of 'shouldering' — must NOT match
    "shouldering the position risk is part of trading.",
    # 'signal' appears as a prefix in 'signatory'
    "the signatory confirmed the block trade.",
    # 'forecast' does not appear in 'forested'
    "the forested area near the data center.",
    # 'expect' does not match 'expectation' (word boundary prevents it)
    "market expectations for volatility remain elevated.",
    # clean factual descriptions the stub or Ollama might produce
    "A sweep of 500 AAPL June 200 calls traded at the ask for $250,000 in total premium.",
    "Total premium paid was $1.2M across 1,000 contracts at the bid.",
    "IV was at the 87th percentile.",
    "Earnings were 3 day(s) away.",
    "A block of 2,000 SPY December 450 puts traded at the mid for $4,000,000 in total premium.",
    # empty string
    "",
])
def test_advice_filter_no_false_positive(clean_text):
    assert FILTER.is_clean(clean_text), f"False positive on: {clean_text!r}"


# ── stub narrative always passes ──────────────────────────────────────────────

def test_advice_filter_stub_passes_minimal_event():
    event = _event()
    narrative = _stub_narrative(event)
    assert FILTER.is_clean(narrative), f"Stub narrative failed filter: {narrative!r}"


def test_advice_filter_stub_passes_with_iv_percentile():
    event = _event(iv_percentile=87.3)
    narrative = _stub_narrative(event)
    assert FILTER.is_clean(narrative), f"Stub narrative (IV) failed filter: {narrative!r}"


def test_advice_filter_stub_passes_with_earnings_context():
    event = _event(iv_percentile=72.0, days_to_earnings=3)
    narrative = _stub_narrative(event)
    assert FILTER.is_clean(narrative), f"Stub narrative (earnings) failed filter: {narrative!r}"


def test_advice_filter_stub_passes_zero_dte():
    event = _event(zero_dte=True, expiry="2026-06-01", contracts=2000, premium_usd=1_200_000.0)
    narrative = _stub_narrative(event)
    assert FILTER.is_clean(narrative), f"Stub narrative (0DTE) failed filter: {narrative!r}"


def test_advice_filter_stub_passes_put_block():
    event = _event(
        underlying="SPY",
        right="put",
        classification="block",
        side="bid",
        contracts=1000,
        premium_usd=3_000_000.0,
        iv_percentile=95.0,
        days_to_earnings=None,
    )
    narrative = _stub_narrative(event)
    assert FILTER.is_clean(narrative), f"Stub narrative (put block) failed filter: {narrative!r}"


# ── FilterResult contract ─────────────────────────────────────────────────────

def test_advice_filter_result_passed_true_on_clean():
    result = FILTER.check("A sweep of 500 AAPL calls traded at the ask.")
    assert result.passed is True
    assert result.violations == ()
    assert bool(result) is True


def test_advice_filter_result_passed_false_on_dirty():
    result = FILTER.check("This is a bullish sweep.")
    assert result.passed is False
    assert "bullish" in result.violations
    assert bool(result) is False


def test_advice_filter_violations_are_unique():
    result = FILTER.check("bullish flow, very bullish, extremely bullish")
    assert result.violations.count("bullish") == 1, "Duplicate violations not deduplicated"


def test_advice_filter_violations_are_lowercased():
    result = FILTER.check("BULLISH and Bearish flow.")
    assert all(v == v.lower() for v in result.violations), (
        f"Violations not lower-cased: {result.violations}"
    )


def test_advice_filter_multiple_distinct_violations():
    result = FILTER.check("The sweep signals a bullish move; smart money is buying.")
    assert not result.passed
    assert len(result.violations) >= 3  # signal, bullish, smart money


def test_advice_filter_is_clean_shorthand_matches_check():
    text = "A block of 1,000 contracts traded."
    assert FILTER.is_clean(text) == FILTER.check(text).passed


def test_advice_filter_empty_string_passes():
    assert FILTER.is_clean("") is True


def test_advice_filter_singleton_type():
    assert isinstance(FILTER, AdviceFilter)


def test_advice_filter_result_is_frozen():
    result = FILTER.check("clean text")
    with pytest.raises((AttributeError, TypeError)):
        result.passed = False  # type: ignore[misc]
