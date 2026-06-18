"""
ShoonyaAdapter — Shoonya (Finvasia) failover adapter (#5).

Zero brokerage on F&O. Day-valid session (re-login daily via headless TOTP; the
old "30-day persistent" claim is stale). Supports MCX segment
(CRUDEOIL, GOLD, SILVER, NATURALGAS) alongside NSE F&O.
No published WebSocket instrument cap (tested at 500+).
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

try:
    import pyotp  # type: ignore[import]
except ImportError:
    pyotp = None  # type: ignore[assignment]

try:
    from api_helper import ShoonyaApiPy  # type: ignore[import]
except ImportError:
    ShoonyaApiPy = None  # type: ignore[assignment,misc]

try:
    from aiokafka import AIOKafkaProducer  # type: ignore[import]
except ImportError:
    AIOKafkaProducer = None  # type: ignore[assignment,misc]

try:
    import valkey  # type: ignore[import]
except ImportError:
    try:
        import redis as valkey  # type: ignore[import,no-redef]
    except ImportError:
        valkey = None  # type: ignore[assignment]

from ..base import BaseMarketDataAdapter
from ..registry import _errors_counter, _ticks_counter
from ..reload import consume_reauth

log = logging.getLogger(__name__)

REDPANDA_BROKERS = os.getenv("REDPANDA_BROKERS", "localhost:9092")
VALKEY_URL = os.getenv("VALKEY_URL", "redis://localhost:6379")

MCX_INSTRUMENTS = ["CRUDEOIL", "GOLD", "SILVER", "NATURALGAS", "COPPER"]


class ShoonyaAdapter(BaseMarketDataAdapter):
    """Shoonya (Finvasia) adapter — failover #5, zero brokerage, MCX support."""

    @property
    def name(self) -> str:
        return "shoonya"

    def __init__(
        self,
        user_id_path: str = "/run/secrets/shoonya_user_id",
        password_path: str = "/run/secrets/shoonya_password",
        totp_secret_path: str = "/run/secrets/shoonya_totp",
        vendor_code_path: str = "/run/secrets/shoonya_vendor_code",
        api_key_path: str = "/run/secrets/shoonya_api_key",
    ) -> None:
        self.user_id_path = Path(user_id_path)
        self.password_path = Path(password_path)
        self.totp_secret_path = Path(totp_secret_path)
        self.vendor_code_path = Path(vendor_code_path)
        self.api_key_path = Path(api_key_path)
        self.tick_count = 0
        self._producer: object | None = None
        self._api: object | None = None
        self._valkey: object | None = None

    def _generate_totp(self) -> str:
        secret = self.totp_secret_path.read_text().strip()
        if pyotp:
            return pyotp.TOTP(secret).now()
        return ""

    def _login(self) -> None:
        if not ShoonyaApiPy:
            return
        user_id = self.user_id_path.read_text().strip()
        password = self.password_path.read_text().strip()
        vendor_code = self.vendor_code_path.read_text().strip()
        api_key = self.api_key_path.read_text().strip()
        totp = self._generate_totp()

        self._api = ShoonyaApiPy()
        self._api.login(  # type: ignore[union-attr]
            userid=user_id,
            password=password,
            twoFA=totp,
            vendor_code=vendor_code,
            api_secret=api_key,
            imei="abc1234",
        )

    async def connect(self) -> None:
        if valkey:
            self._valkey = valkey.from_url(VALKEY_URL, decode_responses=True)  # type: ignore[union-attr]

        if AIOKafkaProducer:
            self._producer = AIOKafkaProducer(bootstrap_servers=REDPANDA_BROKERS)
            await self._producer.start()  # type: ignore[union-attr]

        await asyncio.to_thread(self._login)

        if self._api:
            nse_instruments = await self.get_instruments("NSE")
            mcx_instruments = await self.get_instruments("MCX")
            all_instruments = nse_instruments + mcx_instruments

            subscribe_list = [
                {"exch": i.get("segment", "NSE"), "token": i["instrument_token"]}
                for i in all_instruments
            ]

            self._api.start_websocket(  # type: ignore[union-attr]
                subscribe_callback=self.on_message,
                socket_open_callback=lambda: self._api.subscribe(  # type: ignore[union-attr]
                    instrument=subscribe_list
                ),
                socket_error_callback=self.on_error,
            )

        asyncio.create_task(
            consume_reauth("shoonya", self._reauth, brokers_servers=REDPANDA_BROKERS)
        )

        log.info("shoonya: connected (NSE F&O + MCX commodity)")

    async def _reauth(self) -> None:
        log.info("shoonya: reauth signal — re-running headless TOTP login")
        await asyncio.to_thread(self._login)

    def on_message(self, msg: dict) -> None:
        try:
            price = float(msg.get("lp", 0))
            if price == 0:
                return

            exchange = msg.get("e", "NSE")
            self.tick_count += 1
            if _ticks_counter:
                _ticks_counter.labels(provider="shoonya").inc()

            event = {
                "source": "shoonya",
                "instrument_token": str(msg.get("tk", "")),
                "tradingsymbol": str(msg.get("ts", "")),
                "last_price": price,
                "oi": int(msg.get("oi", 0)),
                "volume": int(msg.get("v", 0)),
                "exchange": exchange,
                "timestamp_ms": 0,
            }
            if self._producer:
                asyncio.get_event_loop().create_task(
                    self._publish(event, str(msg.get("tk", "")))
                )
        except Exception as exc:
            log.error("shoonya on_message error: %s", exc)

    def on_error(self, msg: object) -> None:
        log.error("shoonya websocket error: %s", msg)
        if _errors_counter:
            _errors_counter.labels(provider="shoonya").inc()

    async def _publish(self, event: dict, key: str) -> None:
        if self._producer:
            import json

            payload = json.dumps(event).encode()
            await self._producer.send("flow.raw", value=payload, key=key.encode())  # type: ignore[union-attr]

    async def get_instruments(self, exchange: str = "NSE") -> list[dict]:
        import io
        import zipfile

        cache_key = f"instruments:shoonya:{exchange}"
        if self._valkey:
            import json

            cached = self._valkey.get(cache_key)  # type: ignore[union-attr]
            if cached:
                return json.loads(cached)

        urls = {
            "NSE": "https://api.shoonya.com/NSE_symbols.txt.zip",
            "MCX": "https://api.shoonya.com/MCX_symbols.txt.zip",
        }
        url = urls.get(exchange, urls["NSE"])

        try:
            import aiohttp

            async with aiohttp.ClientSession() as session:
                async with session.get(url) as resp:
                    data = await resp.read()

            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                name = zf.namelist()[0]
                content = zf.read(name).decode("utf-8")

            instruments = []
            for line in content.splitlines()[1:]:
                parts = line.split("|")
                if len(parts) < 4:
                    continue
                instruments.append(
                    {
                        "instrument_token": parts[0],
                        "tradingsymbol": parts[1],
                        "exchange": exchange,
                        "expiry": "",
                        "strike": 0.0,
                        "lot_size": int(parts[2]) if parts[2].isdigit() else 1,
                        "segment": exchange,
                    }
                )

            if self._valkey:
                import json

                self._valkey.setex(cache_key, 86400, json.dumps(instruments))  # type: ignore[union-attr]

            return instruments
        except Exception as exc:
            log.error("shoonya get_instruments(%s) failed: %s", exchange, exc)
            return []
