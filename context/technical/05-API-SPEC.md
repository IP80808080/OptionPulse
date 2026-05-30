# 🔌 OptionPulse — API Specification

> 🌸 **The Whale-tier public API. REST for queries, WebSocket for streaming classified flow. Scoped API keys, per-tier rate limits, descriptive-only data.**

---

## 📚 Table of Contents

- [🧭 Conventions](#-conventions)
- [🔑 Authentication](#-authentication)
- [⏱ Rate Limits](#-rate-limits)
- [📡 REST Endpoints](#-rest-endpoints)
- [🌊 WebSocket Streaming](#-websocket-streaming)
- [📦 Object Schemas](#-object-schemas)
- [❌ Errors](#-errors)

---

## 🧭 Conventions

| Aspect | Value |
|---|---|
| Base URL | `https://api.optionpulse.example/v1` |
| Format | JSON; UTF-8 |
| Versioning | Path-based (`/v1/`), deprecation with notice |
| Time | ISO 8601 UTC |
| Auth | `Authorization: Bearer <api_key>` |

> ❌ **Critical**
> All flow data returned is **descriptive** (counts, premium, strikes, timing, IV). The API never returns directional/predictive fields. This is a compliance boundary (`04-COMPLIANCE-PLAYBOOK.md`).

---

## 🔑 Authentication

API keys are issued per account, scoped, and tier-gated. Pass as a bearer token.

```bash
curl https://api.optionpulse.example/v1/flow/recent \
  -H "Authorization: Bearer op_live_xxxxxxxxxxxxxxxx"
```

> ⚠️ **Important**
> API access is **Whale tier only**, and the requesting account must have a valid subscriber-status attestation on file (`04-COMPLIANCE-PLAYBOOK.md`). Keys for accounts without it are rejected at the gateway.

---

## ⏱ Rate Limits

| Tier | REST req/min | WS connections | Notes |
|---|---|---|---|
| Whale | 120 | 5 | Standard |
| Enterprise | negotiated | negotiated | SLA-backed |

Rate-limit headers on every response:

```text
X-RateLimit-Limit: 120
X-RateLimit-Remaining: 118
X-RateLimit-Reset: 1717000000
```

---

## 📡 REST Endpoints

### `GET /flow/recent`

Recent classified flow events, newest first.

| Query param | Type | Default | Notes |
|---|---|---|---|
| `ticker` | string | — | Filter by underlying |
| `min_premium` | number | 0 | Premium floor (USD) |
| `type` | enum | all | `sweep` \| `block` \| `all` |
| `zero_dte` | bool | false | 0DTE only |
| `limit` | int | 50 | Max 500 |

```bash
curl "https://api.optionpulse.example/v1/flow/recent?ticker=SPY&min_premium=250000&type=sweep&zero_dte=true&limit=20" \
  -H "Authorization: Bearer op_live_xxxxxxxxxxxxxxxx"
```

```json
{
  "data": [
    {
      "id": "evt_01HZX...",
      "ts": "2026-05-30T14:32:10.221Z",
      "underlying": "SPY",
      "expiry": "2026-05-30",
      "zero_dte": true,
      "strike": 530.0,
      "right": "call",
      "contracts": 4000,
      "premium_usd": 3120000,
      "classification": "sweep",
      "side": "ask",
      "side_confidence": 0.82,
      "open_close": "open",
      "iv_percentile": 0.82,
      "narrative": "4,000 SPY 0DTE 530 calls swept across 5 exchanges within 900ms; $3.12M premium; IV at 82nd percentile."
    }
  ],
  "next_cursor": "evt_01HZW..."
}
```

### `GET /flow/{id}`

Single event by id.

```bash
curl https://api.optionpulse.example/v1/flow/evt_01HZX... \
  -H "Authorization: Bearer op_live_xxxxxxxxxxxxxxxx"
```

### `GET /tickers/{ticker}/summary`

Aggregated flow summary for a ticker over a window.

| Query param | Type | Default |
|---|---|---|
| `window` | enum | `1d` (`1h`\|`1d`\|`1w`) |

```bash
curl "https://api.optionpulse.example/v1/tickers/NVDA/summary?window=1d" \
  -H "Authorization: Bearer op_live_xxxxxxxxxxxxxxxx"
```

```json
{
  "underlying": "NVDA",
  "window": "1d",
  "total_premium_usd": 48200000,
  "call_premium_usd": 31100000,
  "put_premium_usd": 17100000,
  "sweep_count": 312,
  "block_count": 41,
  "top_strikes": [
    { "strike": 1200, "right": "call", "premium_usd": 8800000 }
  ]
}
```

### `GET /replay`

Historical flow replay for backtesting (Whale).

| Query param | Type | Notes |
|---|---|---|
| `ticker` | string | required |
| `from` | ISO date | required |
| `to` | ISO date | required |
| `type` | enum | optional |

```bash
curl "https://api.optionpulse.example/v1/replay?ticker=TSLA&from=2026-05-01&to=2026-05-15&type=block" \
  -H "Authorization: Bearer op_live_xxxxxxxxxxxxxxxx"
```

---

## 🌊 WebSocket Streaming

Live classified flow, filtered server-side.

```text
wss://api.optionpulse.example/v1/stream
```

**Connect + subscribe:**

```bash
# using websocat
websocat "wss://api.optionpulse.example/v1/stream" \
  -H "Authorization: Bearer op_live_xxxxxxxxxxxxxxxx"
```

Send a subscription frame after connect:

```json
{ "action": "subscribe",
  "filters": { "tickers": ["SPY","QQQ"], "min_premium": 500000, "zero_dte": true } }
```

Server pushes event frames matching the filter (same schema as `/flow/recent` items):

```json
{ "type": "event", "data": { "id": "evt_...", "underlying": "SPY", "...": "..." } }
```

Control frames:

```json
{ "action": "unsubscribe", "filters": { "tickers": ["QQQ"] } }
{ "action": "ping" }
```

> 💡 **Pro Tip**
> Filter server-side via the subscribe frame, not client-side after receiving everything — it keeps you under bandwidth and respects your rate tier.

---

## 📦 Object Schemas

### FlowEvent

| Field | Type | Notes |
|---|---|---|
| `id` | string | ULID |
| `ts` | ISO 8601 | Event timestamp (UTC) |
| `underlying` | string | Ticker |
| `expiry` | date | Option expiry |
| `zero_dte` | bool | Same-day expiry |
| `strike` | number | Strike price |
| `right` | enum | `call` \| `put` |
| `contracts` | int | Contract count |
| `premium_usd` | number | Total premium |
| `classification` | enum | `sweep` \| `block` \| `single` |
| `side` | enum | `bid` \| `ask` \| `mid` |
| `side_confidence` | number | 0–1 (Lee-Ready confidence) |
| `open_close` | enum | `open` \| `close` \| `unknown` |
| `iv_percentile` | number | 0–1 |
| `narrative` | string | Descriptive-only text |

> ⚠️ **Important**
> `side_confidence` is exposed deliberately — classification is probabilistic, and the API is honest about it. Never present a `side` as certain.

---

## ❌ Errors

Standard HTTP codes + a JSON body.

```json
{ "error": { "code": "rate_limited", "message": "Rate limit exceeded", "retry_after": 12 } }
```

| Code | HTTP | Meaning |
|---|---|---|
| `unauthorized` | 401 | Missing/invalid key |
| `forbidden_tier` | 403 | Not Whale tier, or no status attestation |
| `not_found` | 404 | Unknown resource |
| `rate_limited` | 429 | Slow down; see `retry_after` |
| `server_error` | 500 | Our fault; retry with backoff |

---

*OptionPulse API Spec v1 (`/v1`). Descriptive data only — by design.*
