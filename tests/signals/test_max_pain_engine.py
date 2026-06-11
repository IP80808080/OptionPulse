"""Tests for MaxPainEngine — max pain computation and MAX_PAIN_DIVERGENCE signals."""
from datetime import datetime
from unittest.mock import MagicMock

from services.signals.max_pain.engine import MaxPainEngine

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _make_strike(strike, ce_oi, pe_oi):
    return {"strike": float(strike), "ce_oi": ce_oi, "pe_oi": pe_oi}


# Hand-calculated 5-strike test:
#  LOT_SIZE for NIFTY = 75, spot = 22000
#  CE sellers lose max(0, K - P) * ce_oi * lot for each strike K when price settles at P
#  PE sellers lose max(0, P - K) * pe_oi * lot for each strike K when price settles at P
#
# Strikes: 21800, 21900, 22000, 22100, 22200
# CE OI:    5000,  8000, 10000,  8000,  5000
# PE OI:    5000,  8000, 10000,  8000,  5000  (symmetric → max pain at ATM = 22000)

FIVE_STRIKES_SYMMETRIC = [
    _make_strike(21800, 5000, 5000),
    _make_strike(21900, 8000, 8000),
    _make_strike(22000, 10000, 10000),
    _make_strike(22100, 8000, 8000),
    _make_strike(22200, 5000, 5000),
]

# Asymmetric: heavy PE OI at lower strikes → max pain pulled lower
FIVE_STRIKES_PE_HEAVY = [
    _make_strike(21500, 2000, 50000),
    _make_strike(21600, 2000, 40000),
    _make_strike(21700, 3000, 30000),
    _make_strike(21800, 5000, 10000),
    _make_strike(21900, 8000, 2000),
]


# ---------------------------------------------------------------------------
# compute_and_store: max pain calculation
# ---------------------------------------------------------------------------

class TestComputeAndStore:
    def test_symmetric_oi_max_pain_at_atm(self):
        engine = MaxPainEngine()
        result = engine.compute_and_store(
            "NIFTY", FIVE_STRIKES_SYMMETRIC, 22000.0, datetime.now()
        )
        assert result == 22000.0

    def test_returns_float(self):
        engine = MaxPainEngine()
        result = engine.compute_and_store(
            "NIFTY", FIVE_STRIKES_SYMMETRIC, 22050.0, datetime.now()
        )
        assert isinstance(result, float)

    def test_pe_heavy_shifts_max_pain_lower(self):
        engine = MaxPainEngine()
        result = engine.compute_and_store(
            "NIFTY", FIVE_STRIKES_PE_HEAVY, 21800.0, datetime.now()
        )
        # PE OI concentrated at low strikes → sellers prefer spot to stay low → max pain lower
        assert result <= 21700.0

    def test_single_strike_returns_that_strike(self):
        engine = MaxPainEngine()
        strikes = [_make_strike(22000, 1000, 1000)]
        result = engine.compute_and_store("NIFTY", strikes, 22000.0, datetime.now())
        assert result == 22000.0

    def test_clickhouse_insert_called_with_correct_table(self):
        ch = MagicMock()
        engine = MaxPainEngine(ch_client=ch)
        engine.compute_and_store("NIFTY", FIVE_STRIKES_SYMMETRIC, 22000.0, datetime.now())
        ch.insert.assert_called_once()
        call_args = ch.insert.call_args
        assert call_args[0][0] == "flow.max_pain_history"


# ---------------------------------------------------------------------------
# check_max_pain_divergence
# ---------------------------------------------------------------------------

class TestCheckMaxPainDivergence:
    def test_emits_signal_when_nifty_250_pts_above_threshold(self):
        producer = MagicMock()
        engine = MaxPainEngine(kafka_producer=producer)
        engine.check_max_pain_divergence("NIFTY", max_pain=21750.0, spot=22000.0)
        producer.send.assert_called_once()
        call_kwargs = producer.send.call_args
        payload_bytes = call_kwargs[0][1]
        import json
        event = json.loads(payload_bytes)
        assert event["signal_type"] == "MAX_PAIN_DIVERGENCE"
        assert event["tier_min"] == 1

    def test_does_not_emit_when_below_nifty_threshold(self):
        producer = MagicMock()
        engine = MaxPainEngine(kafka_producer=producer)
        # divergence = 150 < threshold 200
        engine.check_max_pain_divergence("NIFTY", max_pain=21850.0, spot=22000.0)
        producer.send.assert_not_called()

    def test_emits_for_banknifty_above_300_pts(self):
        producer = MagicMock()
        engine = MaxPainEngine(kafka_producer=producer)
        engine.check_max_pain_divergence("BANKNIFTY", max_pain=46000.0, spot=46500.0)
        producer.send.assert_called_once()

    def test_does_not_emit_for_banknifty_below_300_pts(self):
        producer = MagicMock()
        engine = MaxPainEngine(kafka_producer=producer)
        engine.check_max_pain_divergence("BANKNIFTY", max_pain=46200.0, spot=46500.0)
        producer.send.assert_not_called()

    def test_confidence_scales_with_magnitude(self):
        producer = MagicMock()
        engine = MaxPainEngine(kafka_producer=producer)
        engine.check_max_pain_divergence("NIFTY", max_pain=21400.0, spot=22000.0)
        import json
        payload = json.loads(producer.send.call_args[0][1])
        # divergence = 600, threshold = 200 → confidence = min(100, int(600/200*55)) = min(100, 165) = 100
        assert payload["confidence"] == 100

    def test_no_crash_without_producer(self):
        engine = MaxPainEngine()
        engine.check_max_pain_divergence("NIFTY", max_pain=21000.0, spot=22000.0)


# ---------------------------------------------------------------------------
# Hand-verified max pain calculation (explicit)
# ---------------------------------------------------------------------------

class TestHandVerifiedMaxPain:
    def test_three_strike_hand_calculation(self):
        """Explicit 3-strike test verified by hand."""
        # Strikes: 100 (CE OI=10), 110 (CE OI=5, PE OI=5), 120 (PE OI=10)
        # LOT_SIZE for NIFTY = 75
        # At candidate P=100: PE losses = 0; CE losses = (110-100)*5*75 + (120-100)*10*75 = 3750+15000=18750 → total=18750
        # At candidate P=110: CE losses=(120-110)*10*75=7500; PE losses=(110-100)*10*75=7500 → total=15000
        # At candidate P=120: PE losses=(120-100)*10*75+(120-110)*5*75=15000+3750=18750 → total=18750
        # Min loss at P=110 → max_pain = 110
        strikes = [
            _make_strike(100, ce_oi=10, pe_oi=0),
            _make_strike(110, ce_oi=5, pe_oi=5),
            _make_strike(120, ce_oi=0, pe_oi=10),
        ]
        engine = MaxPainEngine()
        result = engine.compute_and_store("NIFTY", strikes, 110.0, datetime.now())
        assert result == 110.0
