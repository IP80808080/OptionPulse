"""
Tests for the five alternative-data scrapers (POSOCO, IMD, MarineTraffic, NPCI, GEM).

Pure parse + classify logic is exercised against inline fixtures (no I/O), and
each ``run_*`` path is driven with mock ClickHouse + Kafka collaborators. Every
scraper must (a) insert a flow.alternative_data row and (b) emit a tier_min=0
FlowEvent on a qualifying signal.
"""

from __future__ import annotations

import json
from datetime import date
from unittest.mock import MagicMock

import pytest

from services.ingestion.alternative.gem import GEMScraper
from services.ingestion.alternative.imd import IMDScraper
from services.ingestion.alternative.marine import MarineTrafficScraper
from services.ingestion.alternative.npci import NPCIScraper
from services.ingestion.alternative.posoco import POSOCOScraper

# ── Helpers ──────────────────────────────────────────────────────────────────


def _ch_with_avg(avg: float | None) -> MagicMock:
    """Mock ClickHouse client whose rolling-avg query returns ``avg``."""
    ch = MagicMock()
    ch.query.return_value.result_rows = [[avg]] if avg is not None else []
    return ch


def _emitted(kafka: MagicMock) -> list[dict]:
    return [json.loads(call.args[1]) for call in kafka.send.call_args_list]


# ── POSOCO ───────────────────────────────────────────────────────────────────

_POSOCO_HTML = """
<table>
  <tr><th>Region</th><th>Generation (MU)</th></tr>
  <tr><td>North</td><td>1,200</td></tr>
  <tr><td>South</td><td>900</td></tr>
  <tr><td>East</td><td>600</td></tr>
  <tr><td>West</td><td>1,100</td></tr>
  <tr><td>All India</td><td>3,800</td></tr>
</table>
"""


def test_posoco_parse_uses_explicit_total():
    data = POSOCOScraper.parse_generation_html(_POSOCO_HTML)
    assert data["total_mu"] == 3800.0
    assert data["north_mu"] == 1200.0
    assert data["west_mu"] == 1100.0


def test_posoco_classify_thresholds():
    s = POSOCOScraper()
    assert s.classify({"total_mu": 116.0}, 100.0) == "POWER_HIGH"  # ratio 1.16
    assert s.classify({"total_mu": 114.0}, 100.0) is None          # ratio 1.14
    assert s.classify({"total_mu": 84.0}, 100.0) == "POWER_LOW"    # ratio 0.84


def test_posoco_classify_handles_missing_avg():
    assert POSOCOScraper().classify({"total_mu": 100.0}, 0.0) is None


@pytest.mark.asyncio
async def test_posoco_run_daily_stores_and_emits():
    kafka = MagicMock()
    ch = _ch_with_avg(1000.0)  # 30-day avg 1000 → 3800 ratio 3.8 → POWER_HIGH

    class _S(POSOCOScraper):
        async def fetch_daily_generation(self):
            return self.parse_generation_html(_POSOCO_HTML)

    await _S(ch_client=ch, kafka_producer=kafka).run_daily()

    ch.insert.assert_called_once()
    assert ch.insert.call_args.args[0] == "flow.alternative_data"
    events = _emitted(kafka)
    assert events[0]["signal_type"] == "POWER_HIGH"
    assert events[0]["tier_min"] == 0


# ── IMD ──────────────────────────────────────────────────────────────────────

_IMD_HTML = """
<table>
  <tr><th>Metric</th><th>Value</th></tr>
  <tr><td>Actual</td><td>880</td></tr>
  <tr><td>Normal</td><td>800</td></tr>
</table>
"""


def test_imd_parse_computes_deviation():
    data = IMDScraper.parse_monsoon_html(_IMD_HTML)
    assert data["cumulative_mm"] == 880.0
    assert data["lpa_mm"] == 800.0
    assert data["deviation_pct"] == 10.0  # (880-800)/800*100


def test_imd_in_monsoon_season():
    assert IMDScraper.in_monsoon_season(date(2026, 7, 15)) is True
    assert IMDScraper.in_monsoon_season(date(2026, 1, 15)) is False


@pytest.mark.asyncio
async def test_imd_run_weekly_skips_outside_monsoon():
    kafka = MagicMock()
    ch = MagicMock()

    class _S(IMDScraper):
        async def fetch_monsoon_data(self):
            raise AssertionError("must not fetch outside monsoon season")

    await _S(ch_client=ch, kafka_producer=kafka).run_weekly(date(2026, 1, 10))
    ch.insert.assert_not_called()
    kafka.send.assert_not_called()


@pytest.mark.asyncio
async def test_imd_run_weekly_emits_in_monsoon():
    kafka = MagicMock()
    ch = MagicMock()

    class _S(IMDScraper):
        async def fetch_monsoon_data(self):
            return self.parse_monsoon_html(
                _IMD_HTML.replace("880", "920")  # deviation 15% > 10%
            )

    await _S(ch_client=ch, kafka_producer=kafka).run_weekly(date(2026, 7, 10))
    ch.insert.assert_called_once()
    events = _emitted(kafka)
    assert events[0]["signal_type"] == "MONSOON"
    assert events[0]["tier_min"] == 0


# ── MarineTraffic ────────────────────────────────────────────────────────────


def test_marine_count_vessels_handles_list_and_dict():
    assert MarineTrafficScraper.count_vessels([{"a": 1}, {"b": 2}]) == 2
    assert MarineTrafficScraper.count_vessels({"data": [{"a": 1}]}) == 1
    assert MarineTrafficScraper.count_vessels(None) == 0


def test_marine_key_defaults_to_secret_path():
    # B-SEC-1: key comes from /run/secrets, never hardcoded.
    s = MarineTrafficScraper()
    assert str(s._api_key_path) == "/run/secrets/marinetraffic_key"


@pytest.mark.asyncio
async def test_marine_run_daily_emits_on_spike():
    kafka = MagicMock()
    ch = _ch_with_avg(10.0)  # avg 10 → 20 vessels is 2.0× > 1.3× → PORT_TRAFFIC

    class _S(MarineTrafficScraper):
        async def fetch_port_traffic(self, port_id):
            return 20

    await _S(ch_client=ch, kafka_producer=kafka).run_daily()

    assert ch.insert.call_count == len(MarineTrafficScraper.INDIAN_PORTS)
    events = _emitted(kafka)
    assert events and all(e["signal_type"] == "PORT_TRAFFIC" for e in events)
    assert all(e["tier_min"] == 0 for e in events)


# ── NPCI ─────────────────────────────────────────────────────────────────────

_NPCI_HTML = """
<table>
  <tr><th>Month</th><th>No. of Transactions (Cr)</th><th>Value (Lakh Cr)</th></tr>
  <tr><td>May 2026</td><td>1,500</td><td>21.5</td></tr>
  <tr><td>Apr 2026</td><td>1,400</td><td>20.0</td></tr>
</table>
"""


def test_npci_parse_latest_row():
    data = NPCIScraper.parse_upi_html(_NPCI_HTML)
    assert data["month"] == "May 2026"
    assert data["transactions_count_cr"] == 1500.0
    assert data["value_lakh_cr"] == 21.5


@pytest.mark.asyncio
async def test_npci_run_monthly_emits_on_growth():
    kafka = MagicMock()
    ch = _ch_with_avg(1000.0)  # 1500 vs 1000 → 50% > 20% → FINTECH_SENTIMENT

    class _S(NPCIScraper):
        async def fetch_upi_stats(self):
            return self.parse_upi_html(_NPCI_HTML)

    await _S(ch_client=ch, kafka_producer=kafka).run_monthly()
    ch.insert.assert_called_once()
    events = _emitted(kafka)
    assert events[0]["signal_type"] == "FINTECH_SENTIMENT"
    assert events[0]["tier_min"] == 0


# ── GEM ──────────────────────────────────────────────────────────────────────


def test_gem_maps_company_name_to_symbol():
    assert GEMScraper.map_company_to_symbol("Larsen & Toubro") == "LT"
    assert GEMScraper.map_company_to_symbol("IRCON International Ltd") == "IRCON"
    assert GEMScraper.map_company_to_symbol("Unknown Pvt Ltd") is None


def test_gem_parse_orders_filters_value_and_status():
    payload = {
        "orders": [
            {"company": "Larsen & Toubro", "status": "awarded", "value_cr": 250},
            {"company": "NCC", "status": "awarded", "value_cr": 50},   # too small
            {"company": "RITES", "status": "pending", "value_cr": 500},  # not awarded
            {"company": "Acme Pvt", "status": "awarded", "value_cr": 300},  # unlisted
        ]
    }
    tenders = GEMScraper.parse_orders(payload)
    assert len(tenders) == 1
    assert tenders[0]["symbol"] == "LT"
    assert tenders[0]["value_cr"] == 250.0


@pytest.mark.asyncio
async def test_gem_run_weekly_emits_tender_award():
    kafka = MagicMock()
    ch = MagicMock()

    class _S(GEMScraper):
        async def fetch_tenders_awarded(self):
            return [{"company": "BEML", "symbol": "BEML", "value_cr": 150.0}]

    await _S(ch_client=ch, kafka_producer=kafka).run_weekly()
    ch.insert.assert_called_once()
    events = _emitted(kafka)
    assert events[0]["signal_type"] == "TENDER_AWARD"
    assert events[0]["underlying_index"] == "BEML"
    assert events[0]["tier_min"] == 0
