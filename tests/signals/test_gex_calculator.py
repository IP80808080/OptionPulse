"""Tests for GEXCalculator — profile, zero crossing, flip detection, percentile."""
import math
from unittest.mock import MagicMock

from services.signals.gex.calculator import GEXCalculator, StrikeGEX

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _make_strike(strike, ce_gamma, ce_oi, pe_gamma, pe_oi):
    return {
        "strike": float(strike),
        "ce_gamma": ce_gamma,
        "ce_oi": ce_oi,
        "pe_gamma": pe_gamma,
        "pe_oi": pe_oi,
    }


NIFTY_SPOT = 22000.0
NIFTY_LOT = 75  # from nse_lot_sizes.yml

FIVE_STRIKES = [
    _make_strike(21800, 0.02, 10000, 0.015, 5000),
    _make_strike(21900, 0.025, 15000, 0.018, 8000),
    _make_strike(22000, 0.03, 20000, 0.03, 20000),  # ATM
    _make_strike(22100, 0.018, 12000, 0.025, 16000),
    _make_strike(22200, 0.010, 8000, 0.02, 12000),
]


# ---------------------------------------------------------------------------
# compute_gex_profile
# ---------------------------------------------------------------------------

class TestComputeGEXProfile:
    def test_total_gex_matches_hand_calculation(self):
        calc = GEXCalculator()
        profile = calc.compute_gex_profile(FIVE_STRIKES, NIFTY_SPOT, "NIFTY")

        expected_total = 0.0
        for s in FIVE_STRIKES:
            lot = NIFTY_LOT
            ce_gex = s["ce_gamma"] * s["ce_oi"] * lot * NIFTY_SPOT ** 2 / 100
            pe_gex = s["pe_gamma"] * s["pe_oi"] * lot * NIFTY_SPOT ** 2 / 100
            expected_total += ce_gex - pe_gex

        assert math.isclose(profile.total_gex, expected_total, rel_tol=0.001)

    def test_per_strike_count_matches_input(self):
        calc = GEXCalculator()
        profile = calc.compute_gex_profile(FIVE_STRIKES, NIFTY_SPOT, "NIFTY")
        assert len(profile.per_strike) == len(FIVE_STRIKES)

    def test_ce_heavy_produces_positive_total_gex(self):
        # CE OI >> PE OI at ATM → dealer net long gamma → positive GEX
        strikes = [_make_strike(22000, 0.03, 50000, 0.03, 1000)]
        calc = GEXCalculator()
        profile = calc.compute_gex_profile(strikes, NIFTY_SPOT, "NIFTY")
        assert profile.total_gex > 0

    def test_fallback_lot_size_for_unknown_symbol(self):
        calc = GEXCalculator()
        strikes = [_make_strike(1000, 0.02, 5000, 0.01, 3000)]
        profile = calc.compute_gex_profile(strikes, 1000.0, "UNKNOWNSYM")
        assert profile.total_gex != 0  # computed with fallback lot size


# ---------------------------------------------------------------------------
# find_zero_crossing
# ---------------------------------------------------------------------------

class TestFindZeroCrossing:
    def test_interpolates_between_opposite_sign_strikes(self):
        calc = GEXCalculator()
        # Cumulative: +100 at strike 100, then -50 net at strike 200 → crosses zero
        per_strike = [
            StrikeGEX(strike=100.0, ce_gex=100.0, pe_gex=0.0, net_gex=100.0),
            StrikeGEX(strike=200.0, ce_gex=0.0, pe_gex=150.0, net_gex=-150.0),
        ]
        result = calc.find_zero_crossing(per_strike)
        # Cumulative at 100 = 100, at 200 = -50. Zero crossing at 100 + 100/(100+50)*100
        assert result is not None
        assert 100.0 < result < 200.0

    def test_returns_none_for_single_strike_no_crossing(self):
        calc = GEXCalculator()
        per_strike = [StrikeGEX(strike=100.0, ce_gex=100.0, pe_gex=0.0, net_gex=100.0)]
        result = calc.find_zero_crossing(per_strike)
        assert result is None

    def test_returns_none_for_empty_input(self):
        calc = GEXCalculator()
        assert calc.find_zero_crossing([]) is None

    def test_ten_strikes_actual_sign_change(self):
        # 5 positive (+10 each → cumulative 50 after strike 500),
        # then 5 strongly negative (-20 each): 50,30,10,-10,-30
        # Sign change happens between strike 700 (cumulative=10) and 800 (cumulative=-10)
        calc = GEXCalculator()
        strikes = [
            StrikeGEX(strike=float(100 * i), ce_gex=10.0, pe_gex=0.0, net_gex=10.0)
            for i in range(1, 6)
        ] + [
            StrikeGEX(strike=float(100 * i), ce_gex=0.0, pe_gex=20.0, net_gex=-20.0)
            for i in range(6, 11)
        ]
        result = calc.find_zero_crossing(strikes)
        assert result is not None
        # Cumulative: 10,20,30,40,50,30,10,-10,-30,-50 — crosses between 700 and 800
        assert 700.0 <= result <= 800.0


# ---------------------------------------------------------------------------
# detect_gex_flip
# ---------------------------------------------------------------------------

class TestDetectGEXFlip:
    def test_flip_when_sign_changes_pos_to_neg(self):
        valkey = MagicMock()
        valkey.get.return_value = b"5000.0"
        calc = GEXCalculator(valkey_client=valkey)
        assert calc.detect_gex_flip("NIFTY", -1000.0) is True

    def test_flip_when_sign_changes_neg_to_pos(self):
        valkey = MagicMock()
        valkey.get.return_value = b"-3000.0"
        calc = GEXCalculator(valkey_client=valkey)
        assert calc.detect_gex_flip("NIFTY", 2000.0) is True

    def test_no_flip_when_sign_stays_positive(self):
        valkey = MagicMock()
        valkey.get.return_value = b"1000.0"
        calc = GEXCalculator(valkey_client=valkey)
        assert calc.detect_gex_flip("NIFTY", 5000.0) is False

    def test_no_flip_when_prev_gex_is_zero(self):
        valkey = MagicMock()
        valkey.get.return_value = None
        calc = GEXCalculator(valkey_client=valkey)
        assert calc.detect_gex_flip("NIFTY", 5000.0) is False

    def test_valkey_set_called_with_new_value(self):
        valkey = MagicMock()
        valkey.get.return_value = b"1000.0"
        calc = GEXCalculator(valkey_client=valkey)
        calc.detect_gex_flip("NIFTY", 2000.0)
        valkey.set.assert_called_once_with("gex:prev:NIFTY", "2000.0")

    def test_returns_false_without_valkey(self):
        calc = GEXCalculator()
        assert calc.detect_gex_flip("NIFTY", -9999.0) is False


# ---------------------------------------------------------------------------
# compute_gex_percentile
# ---------------------------------------------------------------------------

class TestComputeGEXPercentile:
    def _make_ch(self, values: list[float]):
        mock = MagicMock()
        mock.query.return_value = MagicMock(result_rows=[(v,) for v in values])
        return mock

    def test_returns_above_90_when_gex_is_highest(self):
        history = list(range(1, 252))  # 251 values 1..251
        ch = self._make_ch(history)
        calc = GEXCalculator(ch_client=ch)
        pct = calc.compute_gex_percentile("NIFTY", 300.0)
        assert pct > 90.0

    def test_returns_below_10_when_gex_is_lowest(self):
        history = list(range(10, 260))
        ch = self._make_ch(history)
        calc = GEXCalculator(ch_client=ch)
        pct = calc.compute_gex_percentile("NIFTY", -1000.0)
        assert pct < 10.0

    def test_returns_50_for_median_value(self):
        history = list(range(0, 100))  # 0–99
        ch = self._make_ch(history)
        calc = GEXCalculator(ch_client=ch)
        pct = calc.compute_gex_percentile("NIFTY", 50.0)
        assert 40.0 <= pct <= 60.0

    def test_returns_50_when_no_history(self):
        ch = self._make_ch([])
        calc = GEXCalculator(ch_client=ch)
        assert calc.compute_gex_percentile("NIFTY", 1000.0) == 50.0

    def test_returns_50_without_clickhouse(self):
        calc = GEXCalculator()
        assert calc.compute_gex_percentile("NIFTY", 999.0) == 50.0
