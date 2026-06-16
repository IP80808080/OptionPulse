# OptionPulse — API Specification (India, v0.2.0)

> PAID-tier public API. REST for queries, WebSocket for real-time signal streaming. Bearer API keys, per-tier rate limits, descriptive-only signals. SEBI-compliant: no advice, no predictions.

---

## Table of Contents

- [Conventions](#conventions)
- [Authentication](#authentication)
- [Rate Limits](#rate-limits)
- [REST Endpoints](#rest-endpoints)
- [WebSocket Streaming](#websocket-streaming)
- [Object Schemas](#object-schemas)
- [Errors](#errors)

---

## Conventions

| Aspect | Value |
|---|---|
| Base URL | `https://api.optionpulse.example/v1` |
| Format | JSON; UTF-8 |
| Versioning | Path-based (`/v1/`), deprecation with 30-day notice |
| Time | ISO 8601 UTC (convert to IST = UTC+5:30 client-side) |
| Auth | `Authorization: Bearer <api_key>` |
| Currency | All monetary values in INR unless stated |
| Lot sizes | Per NSE F&O lot size schedule (e.g. NIFTY = 75, BANKNIFTY = 35) |
| Data sources | Tick data from 7-broker jugaad stack: Kite (primary), Upstox, Dhan, Fyers, Angel One, Shoonya, Alice Blue. NSE + BSE hidden APIs for option chain, FII/DII, bulk/block deals. Shoonya provides MCX commodity F&O data. |

**COMPLIANCE BOUNDARY (B-AI-1, SEBI IA Regs 2013):** All data returned by this API is descriptive — counts, OI, strikes, IV rank, GEX, PCR, notional values, signal classifications. The API never returns directional signals, price targets, buy/sell recommendations, or any language implying investment advice. Signals describe observed market activity only.

---

## Authentication

API keys are issued per account, scoped by tier, and stored as SHA-256 hashes server-side. Pass as a bearer token.

```bash
curl https://api.optionpulse.example/v1/signals/latest \
  -H "Authorization: Bearer op_in_xxxxxxxxxxxxxxxx"
```

Key format: `op_in_{32 hex chars}` — generated at `services/api/auth/`.

Keys are rejected at the gateway if:
- The key is revoked or expired
- The account tier does not have API access (TRIAL is read-only limited, FREE has no API access)
- The account has no valid status attestation on file (B-CMP-3)

---

## Rate Limits

| Tier | REST req/min | WebSocket connections | Signal history | Notes |
|---|---|---|---|---|
| FOUNDER | Unlimited | Unlimited | Full | Internal only |
| PAID | 60 | 3 | 90 days | ₹499–999/mo |
| TRIAL | 10 | 0 | Today only | Read-only, 7-day max |
| FREE | No API access | — | — | Email/Telegram delivery only |

Rate-limit headers on every response:

```text
X-RateLimit-Limit: 60
X-RateLimit-Remaining: 57
X-RateLimit-Reset: 1749100800
X-Tier: paid
```

When the limit is exceeded, the response is `429` with `retry_after` in seconds.

---

## REST Endpoints

### `GET /v1/signals/latest`

Latest signals across all 25 signal types, newest first. Results are tier-filtered server-side — TRIAL receives EOD signals only (ts older than current session + 15-min delay).

| Query param | Type | Default | Notes |
|---|---|---|---|
| `symbol` | string | — | Filter by underlying: NIFTY, BANKNIFTY, NIFTYFIN, NIFTYMIDCAP, MCX_CRUDE, MCX_GOLD, MCX_SILVER, MCX_NATURALGAS, or stock ticker |
| `signal_type` | enum | all | One of 25 signal types (see schema) |
| `option_type` | enum | all | `CE` or `PE` |
| `min_confidence` | int | 0 | Minimum confidence score 0–100 |
| `min_notional_inr` | number | 0 | Minimum notional in INR |
| `limit` | int | 50 | Max 200 |

```bash
curl "https://api.optionpulse.example/v1/signals/latest?symbol=NIFTY&signal_type=OI_SPIKE&min_confidence=70&limit=20" \
  -H "Authorization: Bearer op_in_xxxxxxxxxxxxxxxx"
```

```json
{
  "data": [
    {
      "id": "sig_01HZX...",
      "ts": "2026-06-05T04:45:10.221Z",
      "ts_ist": "2026-06-05T10:15:10+05:30",
      "underlying_index": "NIFTY",
      "is_index": true,
      "lot_size": 75,
      "expiry_series": "2026-06-05",
      "strike": 24000,
      "option_type": "CE",
      "signal_type": "OI_SPIKE",
      "contracts": 1200,
      "notional_inr": 86400000,
      "oi_change": 90000,
      "oi_5d_avg": 18000,
      "iv_rank": 0.78,
      "confidence": 82,
      "tier_mask": 3,
      "narrative": "NIFTY 24000CE June expiry recorded 90,000 contracts OI addition in the 10:00–10:15 IST window — 5x the 5-day average addition rate. Notional: ₹8.64 Cr. IV rank at 78th percentile."
    }
  ],
  "next_cursor": "sig_01HZW...",
  "meta": {
    "market_session": "open",
    "as_of_ist": "2026-06-05T10:15:10+05:30"
  }
}
```

---

### `GET /v1/signals/history`

Historical signals with date range. PAID tier: up to 90 days. TRIAL: today only.

| Query param | Type | Required | Notes |
|---|---|---|---|
| `symbol` | string | no | Underlying filter |
| `signal_type` | enum | no | Signal type filter |
| `from` | ISO date | yes | Start date (IST) |
| `to` | ISO date | yes | End date (IST), max 90 days from `from` |
| `limit` | int | no | Default 100, max 500 |
| `cursor` | string | no | Pagination cursor from previous response |

```bash
curl "https://api.optionpulse.example/v1/signals/history?symbol=BANKNIFTY&from=2026-05-01&to=2026-05-31&signal_type=PCR_EXTREME" \
  -H "Authorization: Bearer op_in_xxxxxxxxxxxxxxxx"
```

---

### `GET /v1/oi/snapshot`

Option chain OI snapshot for a symbol and expiry. Returns strike-level OI, volume, LTP, and IV.

| Query param | Type | Required | Notes |
|---|---|---|---|
| `symbol` | string | yes | e.g. NIFTY, BANKNIFTY, RELIANCE |
| `expiry` | date | yes | Expiry date YYYY-MM-DD |
| `strike_range` | int | no | Number of strikes ATM ± N (default: all) |

```bash
curl "https://api.optionpulse.example/v1/oi/snapshot?symbol=NIFTY&expiry=2026-06-05&strike_range=10" \
  -H "Authorization: Bearer op_in_xxxxxxxxxxxxxxxx"
```

```json
{
  "symbol": "NIFTY",
  "expiry": "2026-06-05",
  "spot_price": 24150.35,
  "pcr": 0.82,
  "max_pain": 24000,
  "as_of": "2026-06-05T04:30:00Z",
  "chain": [
    {
      "strike": 24000,
      "ce": { "oi": 2450000, "oi_change": 90000, "volume": 312000, "ltp": 185.5, "iv": 12.4 },
      "pe": { "oi": 1820000, "oi_change": -42000, "volume": 198000, "ltp": 62.0, "iv": 13.1 }
    }
  ]
}
```

---

### `GET /v1/gex/current`

Current Gamma Exposure (GEX) for an index. Returns total GEX, per-strike breakdown, and zero-gamma level.

| Query param | Type | Required | Notes |
|---|---|---|---|
| `symbol` | string | yes | Index only: NIFTY, BANKNIFTY, NIFTYFIN, NIFTYMIDCAP |

```bash
curl "https://api.optionpulse.example/v1/gex/current?symbol=NIFTY" \
  -H "Authorization: Bearer op_in_xxxxxxxxxxxxxxxx"
```

```json
{
  "symbol": "NIFTY",
  "spot": 24150.35,
  "gex_total_inr": -2840000000,
  "zero_gamma_level": 24200,
  "gex_flip_zone": { "lower": 24100, "upper": 24300 },
  "dominant_regime": "negative_gamma",
  "top_strikes": [
    { "strike": 24000, "gex_inr": -1200000000 },
    { "strike": 24200, "gex_inr": 980000000 }
  ],
  "as_of": "2026-06-05T04:30:00Z",
  "narrative": "NIFTY total GEX is -₹284 Cr as of 10:00 IST. Zero-gamma level is 24,200. Negative gamma regime — realized volatility tends to exceed implied when spot approaches zero-gamma."
}
```

---

### `GET /v1/pcr/current`

Current Put/Call Ratio for an index.

| Query param | Type | Required | Notes |
|---|---|---|---|
| `symbol` | string | yes | NIFTY, BANKNIFTY, NIFTYFIN, NIFTYMIDCAP |
| `expiry` | date | no | Specific expiry; default: nearest weekly |

```bash
curl "https://api.optionpulse.example/v1/pcr/current?symbol=NIFTY" \
  -H "Authorization: Bearer op_in_xxxxxxxxxxxxxxxx"
```

```json
{
  "symbol": "NIFTY",
  "expiry": "2026-06-05",
  "pcr_oi": 0.82,
  "pcr_volume": 0.91,
  "signal": "PCR_NORMAL",
  "threshold_extreme_low": 0.5,
  "threshold_extreme_high": 1.3,
  "as_of": "2026-06-05T04:30:00Z",
  "narrative": "NIFTY PCR (OI) is 0.82 for the June 5 weekly expiry — within the neutral range (0.5–1.3). No PCR-extreme signal active."
}
```

---

### `GET /v1/bulk-block/today`

Today's NSE/BSE bulk and block deals (public data, T+0 disclosure). Sourced from NSE hidden JSON API and BSE hidden bulk-deal endpoint. No real-time gating — this is public domain.

```bash
curl "https://api.optionpulse.example/v1/bulk-block/today" \
  -H "Authorization: Bearer op_in_xxxxxxxxxxxxxxxx"
```

```json
{
  "date": "2026-06-05",
  "bulk_deals": [
    {
      "exchange": "NSE",
      "symbol": "RELIANCE",
      "client": "ABC MUTUAL FUND",
      "deal_type": "bulk",
      "trade_type": "buy",
      "quantity": 500000,
      "price_inr": 1285.50,
      "notional_inr": 642750000,
      "disclosed_at": "2026-06-05T05:30:00Z"
    }
  ],
  "block_deals": [
    {
      "exchange": "BSE",
      "symbol": "HDFC",
      "client": "FOREIGN PORTFOLIO INVESTOR",
      "deal_type": "block",
      "trade_type": "sell",
      "quantity": 200000,
      "price_inr": 1680.00,
      "notional_inr": 336000000,
      "disclosed_at": "2026-06-05T05:45:00Z"
    }
  ],
  "as_of": "2026-06-05T06:00:00Z"
}
```

---

### `GET /v1/fii-dii/today`

FII and DII net flows for today's session (sourced from NSE/BSE provisional data). Updated at market close.

```bash
curl "https://api.optionpulse.example/v1/fii-dii/today" \
  -H "Authorization: Bearer op_in_xxxxxxxxxxxxxxxx"
```

```json
{
  "date": "2026-06-05",
  "fii": {
    "buy_inr": 8420000000,
    "sell_inr": 7110000000,
    "net_inr": 1310000000,
    "fno_buy_inr": 3200000000,
    "fno_sell_inr": 2850000000,
    "fno_net_inr": 350000000
  },
  "dii": {
    "buy_inr": 5230000000,
    "sell_inr": 4180000000,
    "net_inr": 1050000000
  },
  "signal": "FII_ACCUMULATION",
  "as_of": "2026-06-05T10:15:00Z",
  "narrative": "FII net equity buy of ₹131 Cr observed. FII F&O net: +₹35 Cr. DII net buy: ₹105 Cr. Combined institutional net is positive."
}
```

---

### `GET /v1/vix/current`

India VIX current value and signal.

```bash
curl "https://api.optionpulse.example/v1/vix/current" \
  -H "Authorization: Bearer op_in_xxxxxxxxxxxxxxxx"
```

```json
{
  "vix": 14.32,
  "vix_1d_change": -0.48,
  "vix_5d_avg": 15.10,
  "percentile_52w": 0.31,
  "signal": null,
  "thresholds": {
    "spike": 20.0,
    "extreme": 25.0,
    "calm": 12.0
  },
  "as_of": "2026-06-05T04:30:00Z",
  "narrative": "India VIX is 14.32 — below the 52-week 50th percentile (15.10). No VIX-spike or VIX-threshold signal active."
}
```

---

## WebSocket Streaming

Real-time signal stream. Available to PAID and FOUNDER tiers only. TRIAL tier has no WebSocket access.

```text
wss://api.optionpulse.example/v1/stream
```

Connect and authenticate via the `Authorization` header:

```bash
websocat "wss://api.optionpulse.example/v1/stream" \
  -H "Authorization: Bearer op_in_xxxxxxxxxxxxxxxx"
```

Send a subscription frame after connect. Server-side filtering applies — only signals matching your filter and meeting confidence >= 60 are pushed:

```json
{
  "action": "subscribe",
  "filters": {
    "symbols": ["NIFTY", "BANKNIFTY"],
    "signal_types": ["OI_SPIKE", "OI_VELOCITY", "GEX_FLIP", "PCR_EXTREME"],
    "min_confidence": 70,
    "option_types": ["CE", "PE"],
    "min_notional_inr": 10000000
  }
}
```

Server pushes event frames matching the filter (same schema as `/v1/signals/latest` items):

```json
{
  "type": "signal",
  "data": {
    "id": "sig_01HZX...",
    "ts": "2026-06-05T04:45:10.221Z",
    "underlying_index": "NIFTY",
    "signal_type": "OI_SPIKE",
    "confidence": 82,
    "narrative": "..."
  }
}
```

Heartbeat and control frames:

```json
{ "action": "ping" }
{ "type": "pong", "ts": "2026-06-05T04:45:12Z" }
{ "action": "unsubscribe", "filters": { "symbols": ["BANKNIFTY"] } }
```

The server sends a `tier_info` frame on connect:

```json
{
  "type": "tier_info",
  "tier": "paid",
  "max_connections": 3,
  "market_session": "open"
}
```

Signal delivery ceases outside NSE trading hours (09:15–15:30 IST). The stream stays connected but idle; a `market_closed` control frame is sent at 15:30.

### Dashboard SSE feed (FE1.2)

The web dashboard's real-time feed uses **Server-Sent Events** (`text/event-stream`), not WebSocket — a unidirectional server→client stream with native browser auto-reconnect (ADR-0025). It is consumed by the BFF over the session cookie; the WebSocket protocol above remains the spec for the programmatic PAID API.

```text
GET /api/v1/signals/stream      Accept: text/event-stream
```

Each frame carries the descriptive-only event subset (`id`, `timestamp`, `signal_type`, `symbol`, `confidence`, `tier_min`, `payload`):

```text
id: sig_01HZX...
event: signal
data: {"confidence":82,"id":"sig_01HZX...","signal_type":"OI_SPIKE","symbol":"NIFTY",...}
```

Every event is gated server-side **before serialisation**: FOUNDER receives all; PAID receives the cleared core subset; TRIAL receives only its EOD top-3 majors; an anon connection is rejected (401). Non-founder tiers see only ToS-cleared sources (ADR-0023 `PAID_CLEARED_SOURCES`). The stream re-resolves tier per event and has a bounded connection TTL — a lapsed PAID or day-7-expired TRIAL stops receiving paid data mid-stream and is forced to reconnect (B-CMP-3 / B-DATA-1). `Last-Event-ID` is supported for resume.

### Dashboard read endpoints (FE1.2)

Tier-gated indicator reads over existing derived state, consumed by the dashboard views:

```text
GET /api/v1/dashboard/vix
GET /api/v1/dashboard/pcr/{symbol}
GET /api/v1/dashboard/gex/{symbol}
GET /api/v1/dashboard/max-pain/{symbol}
GET /api/v1/dashboard/oi/{symbol}
GET /api/v1/dashboard/option-chain/{symbol}
```

Each returns one of three shapes. An entitled tier (FOUNDER/PAID) gets the numeric panel (`"status": "ok"`); a lower tier gets a locked teaser carrying only a category + symbol label — **no numeric** (`"status": "locked"`, B-CMP-3); a panel with no backing data gets a `"status": "coming_soon"` shell (never a fabricated value, B-AI-3). The numeric is computed only for an entitled tier, so a locked response structurally cannot leak a restricted value.

```json
{ "panel": "vix", "symbol": "INDIA_VIX", "status": "ok", "vix": 14.27 }
{ "panel": "vix", "symbol": "INDIA_VIX", "status": "locked", "category": "India VIX" }
```

---

## Object Schemas

### FlowEvent (Signal)

| Field | Type | Notes |
|---|---|---|
| `id` | string | ULID |
| `ts` | ISO 8601 | Event timestamp (UTC) |
| `ts_ist` | ISO 8601+05:30 | IST for display |
| `underlying_index` | string | NIFTY, BANKNIFTY, NIFTYFIN, NIFTYMIDCAP, MCX_CRUDE, MCX_GOLD, MCX_SILVER, MCX_NATURALGAS, or stock ticker |
| `is_index` | bool | true for NIFTY/BN/Fin/Midcap; false for stock F&O |
| `lot_size` | int | NSE F&O lot size for this instrument |
| `expiry_series` | date | Expiry date (weekly or monthly) |
| `strike` | int | Strike price in INR |
| `option_type` | enum | `CE` or `PE`; null for non-option signals (e.g. DELIVERY_SPIKE) |
| `signal_type` | enum | One of 25: OI_SPIKE, OI_VELOCITY, OI_DRAIN, PCR_EXTREME, PCR_TREND, SWEEP, BLOCK_DEAL, BULK_DEAL, GEX_FLIP, GEX_EXTREME, MAX_PAIN_DIVERGENCE, INDIA_VIX_SPIKE, INDIA_VIX_THRESHOLD, IV_PERCENTILE_EXTREME, PUT_WRITING, CALL_WRITING, SHORT_COVER, LONG_UNWIND, FII_CAPITULATION, FII_ACCUMULATION, INSIDER_BUY, DELIVERY_SPIKE, SECTOR_ROTATION, EXPIRY_SETUP, YOUTUBE_SENTIMENT |
| `contracts` | int | Contract count; null if not applicable |
| `notional_inr` | number | Total notional in INR |
| `oi_change` | int | OI change (contracts) for this interval |
| `oi_5d_avg` | int | 5-day average OI change for context |
| `pcr` | float | PCR at time of signal; null if not applicable |
| `iv_rank` | float | IV rank 0–1 (0 = lowest, 1 = highest in trailing 52w) |
| `gex_impact` | number | GEX contribution of this strike in INR; null if not applicable |
| `max_pain_strike` | int | Max pain strike at time of signal |
| `confidence` | int | Signal confidence score 0–100 |
| `tier_mask` | int | Bitmask: 1=TRIAL, 2=PAID, 4=FOUNDER |
| `delivery_pct` | float | Delivery % (for DELIVERY_SPIKE signals); null otherwise |
| `fii_net_today` | number | FII net equity flow INR at time of signal; null if not applicable |
| `narrative` | string | Descriptive-only text; never directional or advisory |

**COMPLIANCE (B-AI-1):** The `narrative` field is generated by a deterministic SEBI-framed template engine, then passed through the advice-filter service. Any output containing directional, predictive, or advisory language is blocked and replaced with a sanitized fallback. Words such as "bullish", "bearish", "buy", "sell", "target", "should", "smart money" are blocked by filter rule.

---

### Error Object

```json
{ "error": { "code": "rate_limited", "message": "Rate limit exceeded", "retry_after": 12 } }
```

---

## Errors

Standard HTTP status codes plus a JSON error body.

| Code | HTTP | Meaning |
|---|---|---|
| `unauthorized` | 401 | Missing or invalid API key |
| `forbidden_tier` | 403 | Tier does not have API access, or no valid status attestation |
| `not_found` | 404 | Unknown resource or symbol |
| `rate_limited` | 429 | Limit exceeded; see `retry_after` in seconds |
| `market_closed` | 200 | Request succeeded but market is closed; data is EOD |
| `server_error` | 500 | Internal error; retry with exponential backoff |

---

*OptionPulse API Specification — India F&O, v0.2.0. Descriptive signals only — SEBI compliant by design.*
