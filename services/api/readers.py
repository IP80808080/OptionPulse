"""
Concrete read/stream plumbing for the dashboard (FE1.2) over EXISTING derived state.

This module is the thin glue the dashboard reads through — it adds NO new business
logic, NO new data source, and NO DB migration (B-DATA-1 untouched). Everything is
best-effort and DEFENSIVE: a missing backend, an absent Valkey key, or a query error
yields `None`/`[]` (→ a "coming soon" shell at the route layer), never a fabricated
value (B-AI-3) and never an exception that crashes the request.

Sources (all already populated elsewhere — see the terminal dashboard, P0.5 GEX engine,
the option-chain scraper, and `nse_hub`):
  • Valkey   — `live:vix`, `gex:total:{sym}` (fallback `gex:prev:{sym}` — the key the
               GEX engine actually persists), `live:pcr:{sym}`
  • ClickHouse — `flow.oi_snapshots` (pcr / max_pain / gex_total / OI by strike),
                 `flow.max_pain_history`, `flow.events` (classified signal feed)
  • Redpanda — `flow.enriched` (the live SSE feed; aiokafka lazy-imported)

Boundary posture:
  • B-CMP-3 — every payload passes through `TierGuard` BEFORE serialization. The
    dashboard numeric is only *computed* when the caller's tier is entitled
    (`gate_panel` does not call `build_value` for a locked tier), so a locked/anon
    response structurally CANNOT carry a restricted numeric. The signal feed and SSE
    stream gate each event through `event_visible_to`.
  • B-DATA-1 — non-founder tiers only ever see ToS-cleared sources (ADR-0023
    `PAID_CLEARED_SOURCES`, imported from the paid emailer — single-sourced).
  • B-AI-1 — serialized events carry only descriptive fields; the narrative is already
    advice-filtered upstream (P2.4/P2.5). No directive text is added here.

Pure helpers (`gate_panel`, `event_visible_to`, `serialize_event`, `format_sse`,
`stream_signal_events`) carry NO web dependency and are unit-tested directly via
`asyncio.run` (the SSE core) in the fastapi-less CI image. Backend clients (aiokafka,
clickhouse, valkey) are injected or lazy-imported so importing this module is clean.
"""
from __future__ import annotations

import json
import time
from typing import Callable, Optional

from services.delivery.email.paid_alert_emailer import PAID_CLEARED_SOURCES

# Real-time derived-state panels are PAID-and-above; trial/anon get a locked teaser.
PANEL_MIN_TIER = "paid"

# Human category label shown on a locked tile — NEVER a numeric (B-CMP-3).
PANEL_CATEGORY = {
    "vix": "India VIX",
    "pcr": "Put/Call Ratio",
    "gex": "Gamma Exposure",
    "max_pain": "Max Pain",
    "oi": "Open Interest heatmap",
    "option_chain": "Option chain",
}


# ── low-level defensive accessors (mirror the terminal dashboard) ───────────────────


def _vget(valkey, key: str) -> Optional[str]:
    """Read a Valkey key as text; None on absence / any error."""
    if valkey is None:
        return None
    try:
        val = valkey.get(key)
        if val is None:
            return None
        return val.decode() if isinstance(val, bytes) else str(val)
    except Exception:
        return None


def _ch_rows(ch_client, sql: str, params: Optional[dict] = None) -> list:
    """Run a ClickHouse query, returning result rows; [] on absence / any error.

    BUG-15: callers MUST pass any user-influenced value (e.g. `symbol`) via *params*
    (clickhouse-connect parameter binding), never f-string-interpolated into *sql* —
    raw interpolation is a ClickHouse injection vector. The driver quotes/escapes
    bound parameters.
    """
    if ch_client is None:
        return []
    try:
        result = ch_client.query(sql, parameters=params) if params else ch_client.query(sql)
        return result.result_rows if hasattr(result, "result_rows") else list(result)
    except Exception:
        return []


def _vfloat(valkey, key: str) -> Optional[float]:
    raw = _vget(valkey, key)
    if raw is None:
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


# ── dashboard panel readers (return numeric dict or None → "coming soon") ───────────


def read_vix(valkey) -> Optional[dict]:
    vix = _vfloat(valkey, "live:vix")
    return None if vix is None else {"vix": vix}


def read_pcr(valkey, ch_client, symbol: str) -> Optional[dict]:
    pcr = _vfloat(valkey, f"live:pcr:{symbol}")
    if pcr is None:
        rows = _ch_rows(
            ch_client,
            "SELECT pcr FROM flow.oi_snapshots "
            "WHERE symbol = %(symbol)s ORDER BY snapshot_time DESC LIMIT 1",
            {"symbol": symbol},
        )
        if rows and rows[0][0] is not None:
            pcr = float(rows[0][0])
    return None if pcr is None else {"pcr": pcr}


def read_gex(valkey, symbol: str) -> Optional[dict]:
    # `gex:total:{sym}` is the spec key; fall back to `gex:prev:{sym}`, which is what
    # the P0.5 GEX engine actually persists (the last computed total).
    raw = _vfloat(valkey, f"gex:total:{symbol}")
    if raw is None:
        raw = _vfloat(valkey, f"gex:prev:{symbol}")
    return None if raw is None else {"gex_total": raw}


def read_max_pain(ch_client, symbol: str) -> Optional[dict]:
    rows = _ch_rows(
        ch_client,
        "SELECT max_pain_strike, spot_price, divergence_points "
        "FROM flow.max_pain_history "
        "WHERE symbol = %(symbol)s ORDER BY snapshot_time DESC LIMIT 1",
        {"symbol": symbol},
    )
    if not rows:
        return None
    r = rows[0]
    out = {"max_pain": float(r[0])}
    if len(r) > 1 and r[1] is not None:
        out["spot_price"] = float(r[1])
    if len(r) > 2 and r[2] is not None:
        out["divergence_points"] = float(r[2])
    return out


def read_oi_heatmap(ch_client, symbol: str, limit: int = 100) -> Optional[dict]:
    rows = _ch_rows(
        ch_client,
        "SELECT strike, option_type, oi, oi_delta "
        "FROM flow.oi_snapshots "
        f"WHERE symbol = %(symbol)s ORDER BY snapshot_time DESC LIMIT {int(limit)}",
        {"symbol": symbol},
    )
    if not rows:
        return None
    strikes = [
        {
            "strike": float(r[0]),
            "option_type": r[1],
            "oi": int(r[2]) if r[2] is not None else 0,
            "oi_delta": int(r[3]) if r[3] is not None else 0,
        }
        for r in rows
    ]
    return {"strikes": strikes}


def read_option_chain(ch_client, symbol: str, limit: int = 200) -> Optional[dict]:
    rows = _ch_rows(
        ch_client,
        "SELECT strike, option_type, oi, last_price, iv "
        "FROM flow.oi_snapshots "
        f"WHERE symbol = %(symbol)s ORDER BY snapshot_time DESC LIMIT {int(limit)}",
        {"symbol": symbol},
    )
    if not rows:
        return None
    strikes = [
        {
            "strike": float(r[0]),
            "option_type": r[1],
            "oi": int(r[2]) if r[2] is not None else 0,
            "last_price": float(r[3]) if r[3] is not None else 0.0,
            "iv": float(r[4]) if r[4] is not None else None,
        }
        for r in rows
    ]
    return {"strikes": strikes}


# ── signal-feed readers (REST) ──────────────────────────────────────────────────────


def _normalize_event(row: tuple, columns: tuple) -> dict:
    """Map a ClickHouse `flow.events` row to the dict shape the tier gate expects."""
    d = dict(zip(columns, row))
    underlying = d.get("underlying_index") or d.get("underlying") or ""
    return {
        "timestamp": str(d.get("ts", "")),
        "signal_type": d.get("signal_type", ""),
        "symbol": underlying,
        "underlying_index": underlying,
        "confidence": d.get("confidence") or 0,
        "tier_min": d.get("tier_min", 99),
        "source": d.get("source", ""),
        "payload": d.get("narrative", "") or "",
    }


_FEED_COLUMNS = (
    "ts",
    "underlying_index",
    "signal_type",
    "confidence",
    "tier_min",
    "source",
    "narrative",
)
_FEED_SELECT = ", ".join(_FEED_COLUMNS)


def make_query_live(ch_client) -> Callable[..., list]:
    """Build the `query_live(limit, tier)` reader the signals router calls.

    Returns the most-recent classified events; per-row tier/source gating happens at
    the router via `can_access_signal` (defence in depth)."""

    def query_live(limit: int = 20, tier: str = "trial") -> list:
        rows = _ch_rows(
            ch_client,
            f"SELECT {_FEED_SELECT} FROM flow.events "
            f"ORDER BY ts DESC LIMIT {int(limit)}",
        )
        return [_normalize_event(r, _FEED_COLUMNS) for r in rows]

    return query_live


def make_query_eod(ch_client) -> Callable[..., list]:
    """Build the `query_eod(symbols, top_n)` reader — EOD top-N per index major."""

    def query_eod(symbols=None, top_n: int = 3) -> list:
        symbols = symbols or ["NIFTY", "BANKNIFTY"]
        out: list = []
        for sym in symbols:
            rows = _ch_rows(
                ch_client,
                f"SELECT {_FEED_SELECT} FROM flow.events "
                "WHERE underlying_index = %(sym)s "
                f"ORDER BY ts DESC LIMIT {int(top_n)}",
                {"sym": sym},
            )
            out.extend(_normalize_event(r, _FEED_COLUMNS) for r in rows)
        return out

    return query_eod


# ── pure tier-gating + serialization (B-CMP-3 / B-DATA-1 / B-AI-1) ──────────────────


def gate_panel(
    tier_guard,
    user_id,
    *,
    panel: str,
    symbol: str,
    build_value: Callable[[], Optional[dict]],
    min_tier: str = PANEL_MIN_TIER,
) -> dict:
    """Tier-gate a dashboard panel.

    The numeric `build_value()` is invoked ONLY when the caller's tier is entitled, so
    a `locked` response structurally cannot carry a restricted numeric (B-CMP-3). A
    `None` value (no backing data) becomes a `coming_soon` shell — never an invented
    number (B-AI-3)."""
    tier = tier_guard.get_user_tier(user_id)
    if not tier_guard.meets_tier(tier, min_tier):
        return {
            "panel": panel,
            "symbol": symbol,
            "status": "locked",
            "category": PANEL_CATEGORY.get(panel, panel),
        }
    value = build_value()
    if value is None:
        return {"panel": panel, "symbol": symbol, "status": "coming_soon"}
    return {"panel": panel, "symbol": symbol, "status": "ok", **value}


def event_visible_to(tier_guard, user_id, event: dict) -> bool:
    """True if this `flow.enriched`/`flow.events` event may reach this user.

    Founder sees everything. Every other tier is additionally constrained to
    ToS-cleared sources (B-DATA-1, ADR-0023) before the per-signal entitlement check
    (B-CMP-3)."""
    tier = tier_guard.get_user_tier(user_id)
    if tier == "founder":
        return True
    if event.get("source", "") not in PAID_CLEARED_SOURCES:
        return False
    return tier_guard.can_access_signal(user_id, event)


# Public-safe, descriptive-only subset emitted over SSE / REST (B-AI-1).
_SAFE_FIELDS = (
    "id",
    "timestamp",
    "signal_type",
    "symbol",
    "underlying_index",
    "confidence",
    "tier_min",
    "payload",
)


def serialize_event(event: dict) -> dict:
    """Project an event onto the descriptive-only public subset (B-AI-1).

    `source` and any internal-only fields are dropped; the narrative (`payload`) is
    already advice-filtered upstream."""
    out = {}
    for k in _SAFE_FIELDS:
        if k in event:
            out[k] = event[k]
    symbol = event.get("symbol") or event.get("underlying_index")
    if symbol and "symbol" not in out:
        out["symbol"] = symbol
    return out


def format_sse(data: dict, *, event_id: str | None = None, event: str = "signal") -> str:
    """Render an SSE frame: optional `id:` (Last-Event-ID reconnect), `event:`, `data:`."""
    lines = []
    if event_id is not None:
        lines.append(f"id: {event_id}")
    lines.append(f"event: {event}")
    lines.append("data: " + json.dumps(data, separators=(",", ":"), sort_keys=True))
    return "\n".join(lines) + "\n\n"


def sse_comment(text: str) -> str:
    """An SSE comment line (`:`-prefixed) — keep-alive / control, ignored by clients."""
    return f": {text}\n\n"


async def stream_signal_events(
    tier_guard,
    user_id,
    consumer,
    *,
    ttl_s: float | None = 3600.0,
    clock: Callable[[], float] = time.monotonic,
    max_events: int | None = None,
):
    """Async-generate gated SSE frames from a `flow.enriched` consumer.

    Re-resolves the caller's tier on EVERY event (acceptance #4): a lapsed paid or a
    day-7-expired trial stops receiving paid data mid-stream. A bounded connection TTL
    forces the client to reconnect (and re-authenticate) so a stale session cannot
    stream forever. Each event is gated by `event_visible_to` BEFORE serialization
    (B-CMP-3 / B-DATA-1); anon/trial_expired match nothing → receive none.

    `consumer` is any async iterator of messages with a `.value` (dict or JSON bytes/
    str). `clock`/`max_events` are injectable so the loop is unit-testable via
    `asyncio.run` without a live broker."""
    start = clock()
    emitted = 0
    async for msg in consumer:
        if ttl_s is not None and (clock() - start) > ttl_s:
            yield sse_comment("ttl-expired; reconnect")
            return
        value = getattr(msg, "value", msg)
        if isinstance(value, (bytes, str)):
            try:
                value = json.loads(value)
            except (ValueError, TypeError):
                continue
        if not isinstance(value, dict):
            continue
        if not event_visible_to(tier_guard, user_id, value):
            continue
        yield format_sse(serialize_event(value), event_id=value.get("id"))
        emitted += 1
        if max_events is not None and emitted >= max_events:
            return
