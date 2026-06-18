"""
reauth — publish a `flow.control.reauth` signal so a live adapter reloads.

After jugaad refreshes a token, the running adapter must pick it up. File-token
brokers watch their token file (see market_data/reload.watch_token_file); self-auth
brokers (angel/shoonya/alice) have no file, so jugaad publishes a control message
they consume to re-run their in-memory login. Same Redpanda topic, both classes.

Guarded: if aiokafka is unavailable the publisher is a no-op (logs once), so the
CLI and tests run without a broker.
"""

from __future__ import annotations

import logging
import os

from services.ingestion.market_data.reload import REAUTH_TOPIC, encode_reauth

log = logging.getLogger(__name__)

REDPANDA_BROKERS = os.getenv("REDPANDA_BROKERS", "localhost:9092")


class ReauthPublisher:
    """Lazily-started aiokafka producer for reauth control messages."""

    def __init__(self, brokers_servers: str | None = None) -> None:
        self._servers = brokers_servers or REDPANDA_BROKERS
        self._producer = None

    async def publish(self, broker: str) -> None:
        try:
            from aiokafka import AIOKafkaProducer
        except Exception:
            log.info("jugaad: aiokafka absent — reauth signal for %s not published", broker)
            return
        if self._producer is None:
            self._producer = AIOKafkaProducer(bootstrap_servers=self._servers)
            await self._producer.start()
        await self._producer.send_and_wait(REAUTH_TOPIC, encode_reauth(broker))
        log.info("jugaad: published reauth signal for %s", broker)

    async def close(self) -> None:
        if self._producer is not None:
            await self._producer.stop()
            self._producer = None
