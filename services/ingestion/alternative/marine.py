"""
MarineTrafficScraper — vessel traffic at major Indian ports.

Vessel counts at container/cargo ports are a near-real-time proxy for trade and
port-operator throughput. A spike above the 30-day average is a read on
port-exposed names. Uses the MarineTraffic free tier.

Emits PORT_TRAFFIC (tier_min=0). Related tickers: ADANIPORTS, GPPL, JSWINFRA.

The API key is read from ``/run/secrets/marinetraffic_key`` at call time
(B-SEC-1) — never hardcoded, never logged.
"""

from __future__ import annotations

import logging
from pathlib import Path

from . import AltDataScraper

log = logging.getLogger(__name__)

_TRAFFIC_SPIKE_MULTIPLIER = 1.3  # count > 1.3× 30-day avg fires the signal


class MarineTrafficScraper(AltDataScraper):
    """Scrapes vessel counts at major Indian ports via the MarineTraffic free tier."""

    SOURCE = "MARINETRAFFIC"

    FREE_API_URL = (
        "https://services.marinetraffic.com/api/getvessel/v:3/{api_key}"
        "/vessel_type:4,6/portid:{port_id}"
    )
    INDIAN_PORTS = {
        "JNPT_NHAVA_SHEVA": "IN_NHV",   # Mumbai
        "MUNDRA": "IN_MUN",             # Adani Ports primary
        "HAZIRA": "IN_HAZ",             # POSCO steel, Essar
        "VISAKHAPATNAM": "IN_VTZ",      # Steel + coal
    }
    RELATED_TICKER = "ADANIPORTS"

    def __init__(
        self,
        session: object = None,
        ch_client: object = None,
        kafka_producer: object = None,
        api_key_path: str = "/run/secrets/marinetraffic_key",
    ) -> None:
        super().__init__(session, ch_client, kafka_producer)
        self._api_key_path = Path(api_key_path)

    def _api_key(self) -> str:
        """Read the MarineTraffic key from the secret file ('' if unavailable)."""
        try:
            return self._api_key_path.read_text().strip()
        except OSError:
            log.warning("MarineTraffic key unavailable at %s", self._api_key_path)
            return ""

    @staticmethod
    def count_vessels(payload: object) -> int:
        """Count vessels in a MarineTraffic getvessel JSON response."""
        if isinstance(payload, dict):
            payload = payload.get("data", payload.get("DATA", []))
        if isinstance(payload, list):
            return len(payload)
        return 0

    async def fetch_port_traffic(self, port_id: str) -> int:
        """Fetch the current vessel count at ``port_id`` (0 on error / no key)."""
        key = self._api_key()
        if not key:
            return 0
        url = self.FREE_API_URL.format(api_key=key, port_id=port_id)
        payload = await self._fetch_json(url)
        return self.count_vessels(payload)

    async def run_daily(self) -> None:  # Cron: 08:00 IST weekdays
        for port_name, port_id in self.INDIAN_PORTS.items():
            count = await self.fetch_port_traffic(port_id)
            if count <= 0:
                continue
            self._store_metric(
                f"vessels_{port_name.lower()}", float(count), {"port_id": port_id}
            )
            avg = self._rolling_avg(f"vessels_{port_name.lower()}", 30)
            if avg and count > _TRAFFIC_SPIKE_MULTIPLIER * avg:
                self._emit("PORT_TRAFFIC", self.RELATED_TICKER, confidence=55.0)
