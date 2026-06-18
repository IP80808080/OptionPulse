"""
reload — make a freshly-written token actually reach a running adapter.

A token rewritten on disk does nothing to a live WebSocket (the adapter captured
the old token at connect time). This module is the coordination layer between the
jugaad token-manager (the single writer) and the adapters:

  * File-token brokers (kite/upstox/dhan/fyers): `watch_token_file` polls the token
    file and fires an async reconnect callback when the content changes — so a new
    token tears down and re-establishes the WebSocket.
  * Self-auth brokers (angel/shoonya/alice): jugaad publishes a `flow.control.reauth`
    message; the adapter consumes it and re-runs its in-memory `_login()`. The pure
    encode/decode/dispatch helpers here are the testable core of that path.
  * `TickLiveness`: a post-connect probe — "token file exists" never means "token
    valid" (an expired token reads fine and the feed just goes silent), so adapters
    track last-tick time and a watchdog can detect a dead feed after market open.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

log = logging.getLogger(__name__)

REAUTH_TOPIC = "flow.control.reauth"


# ── file-token: watch + reconnect ─────────────────────────────────────────────


def _fingerprint(path: Path) -> tuple | None:
    """Cheap change signal: (mtime_ns, size, inode). None if absent/empty."""
    try:
        st = path.stat()
    except OSError:
        return None
    if st.st_size == 0:
        return None
    return (st.st_mtime_ns, st.st_size, st.st_ino)


async def watch_token_file(
    path: str | Path,
    on_change: Callable[[], Awaitable[None]],
    *,
    interval: float = 5.0,
    stop_event: asyncio.Event | None = None,
    max_iterations: int | None = None,
) -> None:
    """Call ``on_change`` whenever the token file's content changes.

    Starts from the current fingerprint (so it only fires on *subsequent* writes,
    not the initial token already loaded at connect). ``max_iterations`` bounds the
    loop for tests; production leaves it None (runs until ``stop_event``).
    """
    p = Path(path)
    last = _fingerprint(p)
    iterations = 0
    while not (stop_event and stop_event.is_set()):
        await asyncio.sleep(interval)
        current = _fingerprint(p)
        if current is not None and current != last:
            last = current
            try:
                await on_change()
            except Exception:
                log.exception("token reload callback failed for %s", p)
        iterations += 1
        if max_iterations is not None and iterations >= max_iterations:
            return


# ── self-auth: reauth control messages ────────────────────────────────────────


def encode_reauth(broker: str) -> bytes:
    return json.dumps({"action": "reauth", "broker": broker}).encode()


def decode_reauth(payload: bytes | str | None) -> str | None:
    """Return the broker name from a reauth message, or None if not one."""
    if payload is None:
        return None
    try:
        raw = payload.decode() if isinstance(payload, bytes) else payload
        msg = json.loads(raw)
    except (ValueError, AttributeError, UnicodeDecodeError):
        return None
    if msg.get("action") != "reauth":
        return None
    broker = msg.get("broker")
    return broker if isinstance(broker, str) and broker else None


async def dispatch_reauth(
    payload: bytes | str | None,
    handlers: dict[str, Callable[[], Awaitable[None]]],
) -> bool:
    """Route a reauth message to the matching broker handler. Returns True if handled."""
    broker = decode_reauth(payload)
    if broker is None or broker not in handlers:
        return False
    try:
        await handlers[broker]()
        return True
    except Exception:
        log.exception("reauth handler failed for %s", broker)
        return False


async def consume_reauth(
    broker: str,
    on_reauth: Callable[[], Awaitable[None]],
    *,
    brokers_servers: str,
    stop_event: asyncio.Event | None = None,
) -> None:
    """Consume the reauth topic and re-login on a matching message.

    No-op (logs once) if aiokafka is unavailable, so adapters can start it
    unconditionally without a hard dependency in tests/local runs.
    """
    try:
        from aiokafka import AIOKafkaConsumer
    except Exception:
        log.info("reload: aiokafka absent — reauth consumer disabled for %s", broker)
        return
    consumer = AIOKafkaConsumer(REAUTH_TOPIC, bootstrap_servers=brokers_servers)
    await consumer.start()
    try:
        async for message in consumer:
            if stop_event and stop_event.is_set():
                break
            await dispatch_reauth(message.value, {broker: on_reauth})
    finally:
        await consumer.stop()


# ── liveness ──────────────────────────────────────────────────────────────────


class TickLiveness:
    """Track time since the last tick so a watchdog can spot a silent dead feed."""

    def __init__(self, stale_after_seconds: float = 120.0) -> None:
        self.stale_after = stale_after_seconds
        self._last_tick_monotonic: float | None = None

    def mark_tick(self, now: float | None = None) -> None:
        # time.monotonic() is thread-safe — on_ticks runs in a WS thread, not the loop.
        self._last_tick_monotonic = time.monotonic() if now is None else now

    def seconds_since_tick(self, now: float | None = None) -> float | None:
        if self._last_tick_monotonic is None:
            return None
        n = time.monotonic() if now is None else now
        return n - self._last_tick_monotonic

    def is_stale(self, now: float | None = None) -> bool:
        gap = self.seconds_since_tick(now)
        if gap is None:
            return False  # never ticked yet ≠ stale (pre-open / cold start)
        return gap > self.stale_after
