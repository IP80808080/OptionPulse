"""
RawEventProducer — thin aiokafka wrapper for publishing to Redpanda.

Falls back to dry-run (log only) when aiokafka is not installed so the
ingestion service can be developed and the options loop exercised without
a running Redpanda broker.

Topic keys are set to the underlying ticker so Redpanda partitions events
by symbol — the classifier can consume a subset of partitions for horizontal
scaling without deduplication complexity.
"""

from __future__ import annotations

import json
import logging
from typing import Any

log = logging.getLogger(__name__)


class RawEventProducer:
    def __init__(self, brokers: str, topic: str) -> None:
        self._brokers = brokers
        self._topic = topic
        self._producer: Any = None
        self._dry_run = False

    async def start(self) -> None:
        try:
            from aiokafka import AIOKafkaProducer

            self._producer = AIOKafkaProducer(
                bootstrap_servers=self._brokers,
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
                key_serializer=lambda k: k.encode("utf-8") if k else None,
            )
            await self._producer.start()
            log.info("producer ready  brokers=%s  topic=%s", self._brokers, self._topic)
        except ImportError:
            log.warning(
                "aiokafka not installed — dry-run mode "
                "(events logged, not published to Redpanda). "
                "pip install aiokafka to enable."
            )
            self._dry_run = True
        except Exception as exc:
            log.warning(
                "Redpanda unreachable (%s) — dry-run mode. "
                "Start Redpanda with: docker compose up -d redpanda",
                exc,
            )
            self._dry_run = True

    async def stop(self) -> None:
        if self._producer is not None:
            await self._producer.stop()

    async def send(self, event: dict) -> None:
        if self._dry_run:
            log.debug("dry-run  topic=%-20s  id=%s", self._topic, event.get("id", "?"))
            return
        key = event.get("underlying") or None
        await self._producer.send(self._topic, value=event, key=key)
