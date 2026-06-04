"""
Unit tests for the delivery FilterEngine.

Tests cover:
- Pass-all filter (all criteria empty) matches everything
- Ticker whitelist pass/fail
- Classification whitelist pass/fail
- Side whitelist pass/fail
- min_premium_usd threshold (boundary, above, below)
- zero_dte_only flag
- Combined criteria (AND semantics)
- Multiple filters returning independent matches
- No matches when event fails all filters
"""

import pytest

from services.delivery.filter_engine import FilterEngine
from services.delivery.models import AlertFilter

# ── Fixtures ───────────────────────────────────────────────────────────────────

_BASE_EVENT = {
    "id": "evt-001",
    "ts": "2026-06-04T12:00:00Z",
    "underlying": "AAPL",
    "expiry": "2026-06-21",
    "zero_dte": False,
    "strike": 200.0,
    "right": "call",
    "contracts": 500,
    "premium_usd": 250_000.0,
    "classification": "sweep",
    "side": "ask",
    "side_confidence": 0.75,
    "open_close": "unknown",
    "iv_percentile": 65.0,
    "narrative": "Large call sweep noted on AAPL at the ask.",
    "is_simulated": False,
    "days_to_earnings": 7,
    "form4_buys_30d": 2,
    "form4_sells_30d": 0,
}


def _filter(**kwargs) -> AlertFilter:
    defaults = {
        "filter_id": "test",
        "label": "test filter",
        "tickers": frozenset(),
        "classifications": frozenset(),
        "sides": frozenset(),
        "min_premium_usd": 0.0,
        "zero_dte_only": False,
        "discord_webhook_url": "",
        "telegram_chat_id": "",
    }
    defaults.update(kwargs)
    if isinstance(defaults.get("tickers"), list):
        defaults["tickers"] = frozenset(defaults["tickers"])
    if isinstance(defaults.get("classifications"), list):
        defaults["classifications"] = frozenset(defaults["classifications"])
    if isinstance(defaults.get("sides"), list):
        defaults["sides"] = frozenset(defaults["sides"])
    return AlertFilter(**defaults)


def _event(**overrides) -> dict:
    ev = dict(_BASE_EVENT)
    ev.update(overrides)
    return ev


# ── Pass-all filter ────────────────────────────────────────────────────────────


def test_passall_filter_matches_any_event():
    engine = FilterEngine([_filter()])
    assert len(engine.match(_event())) == 1


def test_passall_filter_matches_block():
    engine = FilterEngine([_filter()])
    assert len(engine.match(_event(classification="block"))) == 1


# ── Ticker whitelist ───────────────────────────────────────────────────────────


def test_ticker_match_exact():
    engine = FilterEngine([_filter(tickers=frozenset(["AAPL"]))])
    assert len(engine.match(_event(underlying="AAPL"))) == 1


def test_ticker_mismatch():
    engine = FilterEngine([_filter(tickers=frozenset(["TSLA"]))])
    assert len(engine.match(_event(underlying="AAPL"))) == 0


def test_ticker_case_insensitive_via_from_dict():
    f = AlertFilter.from_dict(
        {"filter_id": "x", "label": "x", "tickers": ["aapl"], "discord_webhook_url": ""}
    )
    engine = FilterEngine([f])
    assert len(engine.match(_event(underlying="AAPL"))) == 1


def test_ticker_multi_allowlist():
    engine = FilterEngine([_filter(tickers=frozenset(["AAPL", "TSLA"]))])
    assert len(engine.match(_event(underlying="TSLA"))) == 1
    assert len(engine.match(_event(underlying="MSFT"))) == 0


# ── Classification whitelist ───────────────────────────────────────────────────


def test_classification_match_sweep():
    engine = FilterEngine([_filter(classifications=frozenset(["sweep"]))])
    assert len(engine.match(_event(classification="sweep"))) == 1


def test_classification_mismatch():
    engine = FilterEngine([_filter(classifications=frozenset(["block"]))])
    assert len(engine.match(_event(classification="sweep"))) == 0


def test_classification_multi():
    engine = FilterEngine([_filter(classifications=frozenset(["sweep", "block"]))])
    assert len(engine.match(_event(classification="sweep"))) == 1
    assert len(engine.match(_event(classification="block"))) == 1
    assert len(engine.match(_event(classification="single"))) == 0


# ── Side whitelist ─────────────────────────────────────────────────────────────


def test_side_match():
    engine = FilterEngine([_filter(sides=frozenset(["ask"]))])
    assert len(engine.match(_event(side="ask"))) == 1


def test_side_mismatch():
    engine = FilterEngine([_filter(sides=frozenset(["bid"]))])
    assert len(engine.match(_event(side="ask"))) == 0


# ── min_premium_usd threshold ─────────────────────────────────────────────────


def test_min_premium_exact_boundary_passes():
    engine = FilterEngine([_filter(min_premium_usd=250_000.0)])
    assert len(engine.match(_event(premium_usd=250_000.0))) == 1


def test_min_premium_above_passes():
    engine = FilterEngine([_filter(min_premium_usd=100_000.0)])
    assert len(engine.match(_event(premium_usd=250_000.0))) == 1


def test_min_premium_below_fails():
    engine = FilterEngine([_filter(min_premium_usd=500_000.0)])
    assert len(engine.match(_event(premium_usd=250_000.0))) == 0


def test_min_premium_zero_passes_all():
    engine = FilterEngine([_filter(min_premium_usd=0.0)])
    assert len(engine.match(_event(premium_usd=1.0))) == 1


# ── zero_dte_only ──────────────────────────────────────────────────────────────


def test_zero_dte_only_passes_when_true():
    engine = FilterEngine([_filter(zero_dte_only=True)])
    assert len(engine.match(_event(zero_dte=True))) == 1


def test_zero_dte_only_fails_when_false():
    engine = FilterEngine([_filter(zero_dte_only=True)])
    assert len(engine.match(_event(zero_dte=False))) == 0


def test_zero_dte_false_passes_both():
    engine = FilterEngine([_filter(zero_dte_only=False)])
    assert len(engine.match(_event(zero_dte=True))) == 1
    assert len(engine.match(_event(zero_dte=False))) == 1


# ── Combined criteria (AND semantics) ─────────────────────────────────────────


def test_combined_all_pass():
    engine = FilterEngine([
        _filter(
            tickers=frozenset(["AAPL"]),
            classifications=frozenset(["sweep"]),
            sides=frozenset(["ask"]),
            min_premium_usd=100_000.0,
            zero_dte_only=False,
        )
    ])
    assert len(engine.match(_event())) == 1


def test_combined_one_criterion_fails():
    engine = FilterEngine([
        _filter(
            tickers=frozenset(["AAPL"]),
            classifications=frozenset(["block"]),  # event is "sweep" → fail
            min_premium_usd=100_000.0,
        )
    ])
    assert len(engine.match(_event())) == 0


# ── Multiple filters ───────────────────────────────────────────────────────────


def test_multiple_filters_independent():
    f1 = _filter(filter_id="f1", classifications=frozenset(["sweep"]))
    f2 = _filter(filter_id="f2", tickers=frozenset(["AAPL"]))
    engine = FilterEngine([f1, f2])
    matches = engine.match(_event())
    assert len(matches) == 2
    ids = {m.filter_id for m in matches}
    assert ids == {"f1", "f2"}


def test_multiple_filters_only_one_matches():
    f1 = _filter(filter_id="f1", classifications=frozenset(["sweep"]))
    f2 = _filter(filter_id="f2", classifications=frozenset(["block"]))
    engine = FilterEngine([f1, f2])
    matches = engine.match(_event(classification="sweep"))
    assert len(matches) == 1
    assert matches[0].filter_id == "f1"


def test_no_filters_no_matches():
    engine = FilterEngine([])
    assert engine.match(_event()) == []


# ── AlertFilter.from_dict round-trip ──────────────────────────────────────────


def test_from_dict_defaults():
    f = AlertFilter.from_dict({"filter_id": "x", "label": "y", "discord_webhook_url": ""})
    assert f.tickers == frozenset()
    assert f.classifications == frozenset()
    assert f.min_premium_usd == 0.0
    assert not f.zero_dte_only


def test_from_dict_full():
    f = AlertFilter.from_dict({
        "filter_id": "abc",
        "label": "TSLA blocks",
        "tickers": ["TSLA", "nvda"],
        "classifications": ["block"],
        "sides": ["bid"],
        "min_premium_usd": 500000,
        "zero_dte_only": True,
        "discord_webhook_url": "https://discord.example",
        "telegram_chat_id": "-100123",
    })
    assert "TSLA" in f.tickers
    assert "NVDA" in f.tickers
    assert f.classifications == frozenset(["block"])
    assert f.zero_dte_only is True
    assert f.min_premium_usd == 500_000.0
