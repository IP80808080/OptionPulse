# OptionPulse — Roadmap & Phases (God-Tier Plan, v0.2.0)

> Gated phases, not date-locked. Every phase has an exit gate with measurable criteria. You do not
> advance until the gate is met. The founder is the first user. The product must be useful to you
> personally — at god-mode power — before it is offered to anyone else.

---

## Table of Contents

- [Tier System & Philosophy](#tier-system--philosophy)
- [Part 1 — Backend](#part-1--backend)
  - [P0 — Foundation & Jugaad Stack](#p0--foundation--jugaad-stack)
  - [P1 — Ingestion & All 25 Signal Classifiers](#p1--ingestion--all-25-signal-classifiers)
  - [P2 — Enrichment & AI Intelligence](#p2--enrichment--ai-intelligence)
  - [P3 — Delivery, Billing & 3-Tier Routing](#p3--delivery-billing--3-tier-routing)
  - [FOUNDER — Personal Command Center](#founder--personal-command-center)
  - [PAID — Public Paid Tier Launch](#paid--public-paid-tier-launch)
  - [TRIAL — Public Free Trial Launch](#trial--public-free-trial-launch)
- [Part 2 — Frontend](#part-2--frontend)
  - [FE1 — Web Dashboard](#fe1--web-dashboard)
  - [FE2 — PDF Report Generation](#fe2--pdf-report-generation)
  - [FE3 — Alert Management UI](#fe3--alert-management-ui)
  - [P5 — Scale & Break-Even](#p5--scale--break-even)
- [Phase Gates Summary](#phase-gates-summary)
- [Signal Availability Matrix](#signal-availability-matrix)

---

## Tier System & Philosophy

### The Three Tiers

```
TIER 0 — FOUNDER (YOU)
  Real-time < 500ms | All 7 broker APIs | All 25 signals + MCX commodity F&O | Zero restrictions
  WhatsApp + Personal Telegram + Desktop + CLI terminal
  Free forever — you own the code

TIER 1 — PUBLIC PAID (₹499–999/month)
  Near-real-time (15-min delay on options) | Kite only | Core signals
  Email + Telegram channel | Limited custom filters

TIER 2 — PUBLIC FREE TRIAL (7 days only, then hard paywall)
  EOD signals only | Nifty 50 + Bank Nifty only | Top 3 signals/day
  Email digest only | Traffic funnel → conversion engine
```

### The Jugaad Stack (Zero marginal cost, fully legal)

| Source | Method | Rate / Limit | Purpose |
|---|---|---|---|
| Zerodha Kite Connect | WebSocket + REST | 3000 instruments | Primary live F&O feed |
| Upstox API v2 | WebSocket + REST | 200 instruments/conn | Failover #1 |
| Dhan API | WebSocket + REST | Persistent token | Failover #2 |
| Fyers API | WebSocket + REST | Free tier | Failover #3 |
| Angel One SmartAPI | WebSocket + REST | Free tier | Failover #4 |
| Shoonya (Finvasia) API | WebSocket + REST | Free, zero brokerage | Failover #5 |
| Alice Blue ANT API | WebSocket + REST | Free tier | Failover #6 |
| NSE hidden JSON APIs | HTTP + session cookie | 1 req/3 min/endpoint | Option chain, FII/DII, VIX, PCR |
| Alpha Vantage | REST | 3 keys × 5/min = 15/min | Historical |
| Twelve Data | REST | 3 keys × 800/day | Historical |
| NSE Bhavcopy | HTTP download | Daily ZIP | EOD canonical F&O data |
| NSE Bulk/Block Deals | HTTP download | Daily CSV | Equity large trades |
| youtube-transcript-api | MIT library | Unlimited | ET Now / Zee Business transcripts |
| Telethon | Open Telegram API | Rate-limited | Public financial channels |
| PRAW (Reddit) | REST | 100 req/min | r/IndianStreetBets sentiment |
| POSOCO API | HTTP | Daily | Power generation → industrial proxy |
| IMD monsoon data | HTTP | Daily | Agriculture stocks proxy |
| MarineTraffic free | HTTP | Free tier | Port traffic → Adani, JSW |
| NPCI UPI data | HTTP | Monthly | Fintech sentiment proxy |

### NSE Hidden JSON API Reference

```
Option chain (indices): https://nseindia.com/api/option-chain-indices?symbol=NIFTY
Option chain (equities): https://nseindia.com/api/option-chain-equities?symbol=RELIANCE
FII/DII trade data:      https://nseindia.com/api/fiidiiTradeReact
PCR all combined:        https://nseindia.com/api/liveanalysis-pcr-allcombined
All indices + VIX:       https://nseindia.com/api/allIndices
Market status:           https://nseindia.com/api/marketStatus
Corporate announcements: https://nseindia.com/api/corporate-announcements

Auth: GET https://nseindia.com first (acquires session cookie)
Headers: Cookie: <session>, User-Agent: Mozilla/5.0..., Referer: https://nseindia.com/
Rate: 1 request per 3 minutes per endpoint (polite — avoids IP block)
```

### Phasing Philosophy

No OPRA license. No $1,500/month vendor. No 6-month wait. NSE Bhavcopy is public domain. Kite
Connect is free for Zerodha account holders. Seven broker APIs combined give 20+ ticks/second with
full redundancy (Shoonya adds zero-brokerage account advantage; Alice Blue adds a separate
instrument pool). MCX commodity F&O (Gold, Silver, Crude, Natural Gas) available via Shoonya and
Dhan which carry MCX segment access. BSE hidden APIs supplement NSE endpoints for bulk/block deals
and index data. Each phase has a measurable exit gate. Backend is complete before any frontend
work begins. The founder is user zero.

---

## Part 1 — Backend

---

### P0 — Foundation & Jugaad Stack

**Objective:** Build the complete data plumbing. By end of P0, the founder receives a daily email
digest with real F&O data, the jugaad stack is operational across all 5 broker APIs, and the NSE
hidden JSON scraper is running. No signal classifiers yet — just data in, data stored, data
delivered to you personally.

---

#### Workstream 1 — Jugaad Stack Setup (7 Broker APIs)

| Task | Detail |
|---|---|
| `DataVendorAdapter` interface | Abstract base class: `connect()`, `disconnect()`, `subscribe(instruments: list[str])`, `unsubscribe(instruments: list[str])`, `stream_ticks() -> AsyncGenerator[Tick, None]`, `get_option_chain(underlying, expiry) -> OptionChain`, `get_historical(instrument, from_dt, to_dt, interval) -> list[OHLCV]`, `get_instruments() -> list[Instrument]`. Defined in `services/data-hub/adapters/base.py`. |
| `KiteAdapter` | Primary. `kiteconnect` Python SDK. WebSocket via `KiteTicker`. Quote mode: `FULL` (includes OI, depth, OHLC). Subscribes up to 3000 instruments. On disconnect: exponential backoff reconnect (1s → 2s → 4s → max 60s). Credentials from `KITE_API_KEY` + `KITE_ACCESS_TOKEN` env vars (rotated daily via Kite login flow). |
| `UpstoxAdapter` | Failover #1. Upstox API v2 WebSocket. 200 instruments per connection. Pool 5 connections for 1000 instruments. Maps Upstox tick schema to canonical `Tick` model. |
| `DhanAdapter` | Failover #2. Dhan API. Persistent access token (no daily re-login — Dhan's differentiator). WebSocket for live feed. Also carries MCX segment — used for Gold/Silver/Crude commodity F&O ticks. |
| `FyersAdapter` | Failover #3. Fyers API v2. WebSocket feed. Symbol format: `NSE:NIFTY24DEC23000CE`. |
| `AngelOneAdapter` | Failover #4. Angel One SmartAPI. WebSocket feed. Token rotation via TOTP. |
| `ShoonyaAdapter` | Failover #5. Shoonya (Finvasia) API. Zero-brokerage account; free API key. WebSocket feed. Unique advantage: MCX segment access for commodity F&O (Gold, Silver, Crude Oil, Natural Gas). Credentials from `SHOONYA_USER` + `SHOONYA_PASSWORD` + `SHOONYA_TOTP_SECRET` env vars. |
| `AliceBlueAdapter` | Failover #6. Alice Blue ANT API. Free API. WebSocket feed. Instrument pool orthogonal to Kite — useful for gap-fill on stock F&O instruments. Credentials from `ALICEBLUE_CLIENT_ID` + `ALICEBLUE_API_KEY` env vars. |
| `MultiSourceDataHub` | Orchestrator. Active adapter: `ACTIVE_BROKER` env var (default: kite). Auto-failover: if primary disconnects and fails 3 reconnects, promote failover #1. Publishes ticks to Redpanda topic `raw.fo.ticks` regardless of source. MCX ticks published to separate topic `raw.mcx.ticks`. Health endpoint: `/health/data-hub` returns active adapter + tick count last 60s. |
| Kite daily token refresh | Cron at 8:00 AM IST. Playwright headless: logs into Kite web, extracts `access_token` from cookie. Stores in Vault (Doppler). Restarts KiteAdapter. Alert founder if token refresh fails (market opens without live feed). |
| Instrument master loader | Script: downloads NSE F&O instrument master CSV from `https://api.kite.trade/instruments/NFO` on expiry rollover Thursdays. Populates `instruments` table: symbol, lot_size, tick_size, expiry, strike, option_type, underlying. Triggered by cron at 7:00 AM IST on expiry day. |

---

#### Workstream 2 — NSE Option Chain Scraper & Hidden JSON APIs

| Task | Detail |
|---|---|
| NSE session manager | Maintains a valid NSE session cookie. On startup: GET `https://nseindia.com` with full browser UA. Extracts and stores session cookie. Refreshes every 60 minutes (cookies expire). If cookie invalid: re-fetch. Health check: `GET /api/marketStatus` must return 200. |
| Option chain scheduled scraper | Runs every 3 minutes during market hours (9:15–15:30 IST). Fetches: NIFTY option chain, BANKNIFTY option chain. Every 15 minutes: top 20 stock underlyings by OI. Parses: per-strike CE/PE OI, change_in_OI, IV, LTP, volume, bid, ask. Writes raw snapshot to `oi_snapshots` ClickHouse table. Detects > 2% OI change between consecutive snapshots (5-minute window). |
| FII/DII live scraper | Runs at 10:00 AM, 12:00 PM, 3:45 PM IST. Fetches `fiidiiTradeReact`. Parses: FII equity net, FII F&O net (index futures, index options, stock futures, stock options), DII equity net, provisional vs. final flag. Writes to `fii_dii_intraday` table. |
| PCR live scraper | Runs every 5 minutes during market hours. Fetches `liveanalysis-pcr-allcombined`. Extracts PCR for NIFTY, BANKNIFTY, FINNIFTY, MIDCPNIFTY. Writes to `pcr_timeseries` table. |
| India VIX live scraper | Runs every 3 minutes. Fetches `allIndices`. Extracts India VIX value. Writes to `vix_timeseries` table. Triggers immediate `INDIA_VIX_SPIKE` or `INDIA_VIX_THRESHOLD` event if conditions met (see P1). |
| NSE bulk/block deal downloader | Runs at 4:15 PM IST (post-market, after NSE publishes). Downloads `https://nseindia.com/api/historical/bulk-deals` and BSE equivalent. Parses: symbol, date, client_name, deal_type (bulk/block), quantity, price, exchange. Computes `value_cr = quantity * price / 1e7`. Writes to `bulk_block_deals` table. |
| BSE hidden API scraper | BSE exposes undocumented JSON endpoints analogous to NSE. Key endpoints: `https://api.bseindia.com/BseIndiaAPI/api/getScripHeaderData/w?Scrip_cd=<code>` (quote), `https://api.bseindia.com/BseIndiaAPI/api/BulkBlockDeals/w` (bulk/block deals), `https://api.bseindia.com/BseIndiaAPI/api/StockReachHigh/w?Type=<type>` (52-week highs). Runs at same cadence as NSE counterparts. Supplements NSE data — deduplicated by symbol+date+exchange before writing to shared tables. Auth: same session-cookie pattern as NSE (GET `https://bseindia.com` first). |
| MCX commodity data scraper | MCX API: `https://www.mcxindia.com/market-data/commodity-market-watch`. Scrapes Gold, Silver, Crude Oil, Natural Gas: spot price, near-month futures LTP, OI, volume. Runs every 5 minutes during MCX market hours (9:00 AM–11:30 PM IST Mon–Fri). Writes to `mcx_commodity_snapshots` ClickHouse table. Provides macro context for equity signals (Crude → OMC stocks, Gold → jewellery/banking). |
| Rate limiter + anti-block | Token bucket: 1 request per 3 minutes per endpoint. Randomized jitter ±10 seconds. IP rotation: if 429 received, pause 15 minutes, log incident. User-Agent rotates from pool of 5 real browser UAs. |

---

#### Workstream 3 — Bhavcopy Historical Loader & Schema

| Task | Detail |
|---|---|
| Bhavcopy downloader | Cron at 6:30 PM IST on NSE market days. Downloads F&O Bhavcopy ZIP from `https://nseindia.com/content/historical/DERIVATIVES/{YYYY}/{MMM}/fo{DDMMMYYYY}bhav.csv.zip`. Validates: ZIP not empty, CSV row count > 5000 (alert if fewer — likely partial). Extracts CSV. |
| Bhavcopy parser | Parses all F&O rows. Columns mapped: `SYMBOL`, `EXPIRY_DT`, `OPTION_TYP` (CE/PE/-), `STRIKE_PR`, `OPEN`, `HIGH`, `LOW`, `CLOSE`, `SETTLE_PR`, `CONTRACTS`, `VAL_INLAKH`, `OPEN_INT`, `CHG_IN_OI`, `TIMESTAMP`. Instrument type: `OPTSTK` / `OPTIDX` / `FUTSTK` / `FUTIDX`. Writes to ClickHouse `flow.events` with `source='bhavcopy'`. Idempotent: skip rows already present by date+symbol+strike+expiry PK. |
| `flow.events` schema upgrade | Migration: add fields `lot_size INT`, `expiry_series DATE`, `underlying_index ENUM('NIFTY','BANKNIFTY','FINNIFTY','MIDCPNIFTY','STOCK')`, `option_type ENUM('CE','PE','FUT')`, `strike DECIMAL(10,2)`, `contract_type ENUM('weekly','monthly')`, `days_to_expiry INT`, `is_weekly_expiry BOOL`, `iv FLOAT`, `notional_value_lakh FLOAT`, `source ENUM('kite','upstox','dhan','fyers','angelone','shoonya','aliceblue','bhavcopy','nse_scrape','bse_scrape','mcx_scrape')`. Remove US-specific fields: `dark_pool_flag`, `is_simulated`. Partition by `toYYYYMM(timestamp)`. Order by `(underlying_index, symbol, expiry_series, option_type, strike, timestamp)`. TTL: raw ticks 90 days; daily aggregates permanent. |
| `oi_snapshots` table | ClickHouse. Schema: `captured_at DateTime`, `underlying String`, `expiry Date`, `strike Float64`, `option_type Enum('CE','PE')`, `oi UInt64`, `change_in_oi Int64`, `iv Float32`, `ltp Float32`, `volume UInt32`, `bid Float32`, `ask Float32`, `source Enum('kite','upstox','dhan','fyers','angelone','shoonya','aliceblue','nse_scrape','bse_scrape')`. Partitioned by day. |
| `bulk_block_deals` table | ClickHouse. Schema: `date Date`, `symbol String`, `client_name String`, `deal_type Enum('bulk','block')`, `quantity UInt64`, `price Float32`, `value_cr Float32`, `exchange Enum('NSE','BSE')`, `loaded_at DateTime`. Append-only. |
| `pcr_timeseries` table | ClickHouse. Schema: `captured_at DateTime`, `underlying String`, `pcr Float32`, `total_ce_oi UInt64`, `total_pe_oi UInt64`. |
| `vix_timeseries` table | ClickHouse. Schema: `captured_at DateTime`, `vix Float32`, `change_pct Float32`. |
| `fii_dii_intraday` table | ClickHouse. Schema: `captured_at DateTime`, `fii_equity_net_cr Float32`, `fii_fo_index_futures_net_cr Float32`, `fii_fo_index_options_net_cr Float32`, `fii_fo_stock_futures_net_cr Float32`, `fii_fo_stock_options_net_cr Float32`, `dii_equity_net_cr Float32`, `is_provisional Bool`. |
| `mcx_commodity_snapshots` table | ClickHouse. Schema: `captured_at DateTime`, `commodity Enum('GOLD','SILVER','CRUDEOIL','NATURALGAS')`, `expiry Date`, `ltp Float32`, `change_pct Float32`, `oi UInt64`, `volume UInt32`, `source LowCardinality(String)`. Partitioned by `toYYYYMM(captured_at)`. Used as macro context enrichment for equity signals (e.g., Crude spike → flag OMC sector). |
| Historical Bhavcopy backfill | One-time script: downloads and loads 2 years of Bhavcopy ZIPs into ClickHouse. Required for 52-week percentile calculations in P1/P2. Downloads in parallel (5 workers), skips already-loaded dates. Estimated: ~500 ZIPs, ~4 hours. |

---

#### Workstream 4 — GEX (Gamma Exposure) Engine

| Task | Detail |
|---|---|
| GEX theory implementation | Gamma Exposure = sum over all strikes of (Gamma × OI × Lot_Size × Spot²/100). Sign: long calls (dealers short gamma = negative GEX), long puts (dealers long gamma = positive GEX). Net GEX = GEX_calls - GEX_puts. Positive net GEX = dealers suppress volatility (mean-reverting regime). Negative net GEX = dealers amplify moves (trending regime). |
| Black-Scholes Greeks engine | Python: compute Gamma from IV, strike, spot, time_to_expiry, risk_free_rate (use 6.5% RBI repo rate). For each option in OI snapshots. Vectorized with NumPy for performance. |
| `gex_snapshots` table | ClickHouse. Schema: `computed_at DateTime`, `underlying String`, `expiry Date`, `net_gex Float64`, `gex_calls Float64`, `gex_puts Float64`, `gex_flip_detected Bool`, `gex_52w_pct Float32`. |
| GEX flip detector | Runs after each option chain scrape. If `sign(net_gex_now) != sign(net_gex_prev)`: emit `GEX_FLIP` event. 52-week percentile computed from `gex_snapshots` history. Emit `GEX_EXTREME` if percentile > 95 or < 5. |
| Max pain computation | For each expiry: max pain strike = strike where combined P&L loss for all option writers is maximum. Formula: for each candidate strike, sum |strike_i - candidate| × OI_i for all CE+PE. Max pain = argmin. Emit `MAX_PAIN_DIVERGENCE` if spot > max_pain + 200 (for Nifty) or > max_pain + 300 (for BankNifty). |

---

#### Workstream 5 — Personal Founder Alert Pipeline (Pre-P3)

| Task | Detail |
|---|---|
| Founder email digest (P0 version) | Simple Python script triggered by cron at 7:45 PM IST. Queries ClickHouse for day's Bhavcopy data. Assembles plain-text + HTML email. Sends via SMTP directly to founder email. No Listmonk required at this stage — direct SMTP for speed. Sections: top 5 OI changes, bulk/block deals, VIX, PCR, FII/DII. |
| Founder Telegram bot (P0 version) | Simple Telegram Bot API. Personal chat ID hardcoded in env. Sends daily digest summary as Telegram message (text only). Also sends critical pipeline failure alerts (Bhavcopy download failed, Kite adapter down). |
| Pipeline health monitor | Cron every 15 minutes. Checks: Kite adapter connected (yes/no), last tick received < 2 minutes ago (market hours only), Bhavcopy loaded today (after 7 PM), NSE scraper last run < 10 minutes ago (market hours only), ClickHouse row count today > expected minimum. Alert founder via Telegram if any check fails. |

---

#### Workstream 6 — SEBI / ToS Compliance Audit

| Task | Detail |
|---|---|
| Legal framing document | Draft `docs/LEGAL_FRAMEWORK.md`. States: OptionPulse is a data aggregation and research tool. Not an Investment Adviser under SEBI IA Regulations 2013 (no personalized advice, no portfolio management, no fee-based advice). Not a Research Analyst under SEBI RA Regulations 2014 (no research reports with buy/sell recommendations). Produces only descriptive data narratives. User bears all investment decisions. |
| Broker ToS review | Read and document: Zerodha Kite Connect ToS (Section on data redistribution), Upstox API ToS, Dhan ToS, Fyers ToS, Angel One ToS, Shoonya (Finvasia) API ToS, Alice Blue ANT API ToS. Key question: can you aggregate ticks from their API and use for signals to your own subscribers? Document findings in `docs/COMPLIANCE_NOTES.md`. Note: Shoonya and Alice Blue carry the same derive-only, no-raw-redistribution restriction as Kite Connect. Red lines: if any broker explicitly prohibits derived signals (not just raw ticks), limit to founder-only use of that feed and use only Bhavcopy for subscriber signals. |
| NSE API terms review | NSE website terms for programmatic access to public endpoints. Document: Bhavcopy is public domain. Option chain API — no explicit prohibition for personal/research use. Rate limits: respect 1-req/3-min policy. Document in `docs/COMPLIANCE_NOTES.md`. |
| Advice-filter v1 (banned phrases) | Python module `services/advice-filter/filter.py`. Banned word/phrase list (50+ entries): buy, sell, target, stop loss, bullish, bearish, long, short (as recommendation), accumulate, avoid, breakout imminent, smart money, operator activity, FII trap, must, should, guaranteed, sure shot, "price will", "expect it to", "likely to reach", "support at", "resistance at". `filter(text: str) -> FilterResult`. Returns: `{passed: bool, violations: list[str], safe_text: str | None}`. |
| ToS compliance checklist | Checklist (CI-enforced): [ ] Advice-filter running on all AI output paths [ ] No hardcoded credentials in codebase [ ] No buy/sell language in any email template [ ] SEBI disclaimer in every email footer [ ] `status_attestations` append-only constraint present [ ] `audit_log` append-only constraint present. |

---

#### P0 Exit Gate

```
[ ] Bhavcopy downloads and parses daily without error (row count > 5000)
[ ] 2-year historical Bhavcopy backfill complete
[ ] Kite WebSocket adapter connects, streams ticks, reconnects on disconnect
[ ] All 6 fallback adapter stubs present and interface-compliant (Upstox, Dhan, Fyers, Angel One, Shoonya, Alice Blue)
[ ] Shoonya MCX segment ticking Gold + Crude Oil contracts to `raw.mcx.ticks`
[ ] BSE hidden API scraper returning bulk/block deal data
[ ] NSE option chain scraper returns valid data for NIFTY + BANKNIFTY
[ ] NSE FII/DII + PCR + VIX scrapers running on schedule
[ ] GEX engine computing net GEX from option chain snapshots
[ ] Max pain computed daily for next 2 expiries
[ ] Bulk/block deal downloader loading correctly
[ ] ClickHouse schema migrated with all Indian F&O fields
[ ] Founder receives and manually validates 5 consecutive daily email digests
[ ] Spot-check: OI data in digest matches NSE website within 1%
[ ] Spot-check: bulk/block deals exactly match NSE bulk deal page
[ ] Advice-filter v1 in place, all email templates pass
[ ] Kite daily token refresh working automatically
[ ] Pipeline health monitor sending alerts to founder Telegram on failures
```

**Signals available after P0:** None (signals start P1). Data flowing and validated.

---

### P1 — Ingestion & All 25 Signal Classifiers

**Objective:** All 25 signal types firing. Intraday Kite feed classified in real time. Rust
classifier for performance. Alternative data classifiers running. By end of P1, the founder sees
every signal type in the terminal and digest.

---

#### Workstream 1 — Kite WebSocket Full Consumer

| Task | Detail |
|---|---|
| Full F&O instrument subscription | Load complete NSE F&O instrument list from ClickHouse `instruments` table (updated daily). Prioritize: all NIFTY weekly strikes ±2000 points from spot (100+ strikes), all BANKNIFTY weekly strikes ±1500 points (100+ strikes), all FINNIFTY/MIDCPNIFTY monthly strikes, top 100 stock F&O by 20-day average OI. Kite limit: 3000 instruments. Rotate instruments on expiry (new series added morning of rollover). |
| Tick validation and normalization | Pydantic model: `Tick(symbol, timestamp, ltp, volume, oi, change_in_oi, bid, ask, ohlc, source)`. Reject ticks with timestamp > 2s old (stale). Reject ticks with `ltp <= 0`. Enrich with `lot_size` from instruments cache (Redis). Compute `notional_value_lakh = lots_traded * lot_size * ltp / 1e5` (where lots_traded = volume change). Publish to Redpanda `raw.fo.ticks`. |
| Tick throughput target | Kite delivers ~100–500 ticks/second during peak market hours (9:15–10:30 AM, 2:00–3:30 PM). Consumer must process without lag. Benchmark: 1000 ticks/second ingestion with < 100ms processing latency per tick. |
| OI change tracking | Maintain per-instrument OI state in Redis: `oi:{symbol}:{expiry}:{strike}:{option_type}` → current OI. On each tick: compare to previous OI. Compute `oi_delta` and `oi_delta_pct`. Emit `OI_VELOCITY` event if OI adding at > 1 lakh contracts/minute (urgent). Store rolling 60-second OI delta in Redis sorted set for velocity calculation. |
| Dead man's switch | If no ticks received for 5 minutes during market hours: log CRITICAL, send founder Telegram alert, attempt adapter restart. |

---

#### Workstream 2 — Multi-Source Data Hub (Parallel Feeds)

| Task | Detail |
|---|---|
| Active-active multi-feed | Run Kite as primary + one fallback (Upstox or Dhan) in parallel. Compare ticks for same instrument from both feeds. If price diverges > 0.1%: log discrepancy (data quality monitoring). Use primary feed for signals; fallback for gap-fill during primary outages. |
| Feed health scoring | Score each adapter 0–100 based on: tick freshness (< 1s = 100, > 5s = 0), connection stability (uptime % last 1 hour), tick rate vs. expected (market-hours tick rate for subscribed instruments). Auto-promote highest-scoring adapter as active. |
| Instrument coverage gap detection | After instrument subscription, verify tick received for each subscribed instrument within 5 minutes. If no tick: log gap. Alert if > 10% of subscribed instruments have no tick in 15 minutes. |
| Cross-source OI reconciliation | At 3:45 PM IST: compare Kite WebSocket OI vs. NSE option chain scrape OI for top 20 instruments. Log divergence. Expected: < 2% divergence. Flag if > 5% (data quality issue). |

---

#### Workstream 3 — Rust Classifier for All 25 Signal Types

The classifier is the performance-critical hot path. Rust service consuming from Redpanda
`raw.fo.ticks`, applying all 25 signal rules, publishing to `classified.fo.events`.

| Signal | Rule | Thresholds |
|---|---|---|
| **OI_SPIKE** | `change_in_oi_today > N × 5day_avg_change` | Index options: N=5×. Stock options: N=5×. Minimum absolute OI change: 10,000 contracts (index), 1,000 contracts (stock). |
| **OI_VELOCITY** | OI adding at > T contracts/minute | Index: T=100,000/min. Stock: T=10,000/min. Computed over rolling 60-second window from tick stream. Triggers only during market hours. |
| **OI_DRAIN** | OI falling > D% over 30 minutes | D=10% in 30 minutes. OI falling = position unwinding. Flag CE drain (put pressure relieved) vs. PE drain (call pressure relieved). |
| **PCR_EXTREME** | PCR < low_threshold or PCR > high_threshold | Nifty: low=0.5, high=1.5. BankNifty: low=0.5, high=1.5. Computed from `pcr_timeseries`. |
| **PCR_TREND** | PCR moving from neutral to extreme in < 30 min | Neutral band: 0.7–1.2. If PCR moves outside band within 30 minutes: emit PCR_TREND. Rate of change: > 0.1 PCR units per 10 minutes. |
| **SWEEP** | Rapid consecutive fills across strikes | Same underlying + same expiry: ≥ 5 fills within 60 seconds, each ≥ 10 lots, OI increasing each fill, strikes increasing (call sweep up) or decreasing (put sweep down). |
| **BLOCK_DEAL (F&O)** | Single large F&O trade | Index options: ≥ 500 lots. Stock options: ≥ 100 lots. Futures: ≥ 200 lots. Within single 1-second window. |
| **BULK_DEAL (equity)** | From `bulk_block_deals` table | Value > ₹10 Cr. Triggers at 4:15 PM post-load. Immediate alert if > ₹50 Cr. |
| **GEX_FLIP** | Net GEX crosses zero | `sign(gex_now) != sign(gex_prev_snapshot)`. From `gex_snapshots` after each option chain scrape. |
| **GEX_EXTREME** | Net GEX at 52-week extreme | `gex_52w_pct > 95` (extreme positive = suppressed vol) or `gex_52w_pct < 5` (extreme negative = explosive moves). |
| **MAX_PAIN_DIVERGENCE** | Spot vs. max pain spread | NIFTY: spot > max_pain + 200 or < max_pain - 200. BANKNIFTY: spot > max_pain + 300 or < max_pain - 300. |
| **INDIA_VIX_SPIKE** | VIX rises > X% in Y minutes | X=10%, Y=15 minutes. Computed from `vix_timeseries` rolling window. |
| **INDIA_VIX_THRESHOLD** | VIX crosses named threshold | Thresholds: 15 (elevated), 20 (high), 25 (severe), 30 (panic). Trigger on crossing in either direction. |
| **IV_PERCENTILE_EXTREME** | IV rank at extreme | IV rank (vs. 90-day history): > 80% (expensive, mean-revert) or < 20% (cheap, event-play). Per underlying. |
| **PUT_WRITING** | PE OI adding + PE premium rising | PE OI delta > 0 AND PE LTP delta > 0 over 15 minutes. Minimum OI add: 5,000 contracts. Indicates strong support being written at that strike. |
| **CALL_WRITING** | CE OI adding + CE premium rising | CE OI delta > 0 AND CE LTP delta > 0 over 15 minutes. Minimum OI add: 5,000 contracts. Indicates strong resistance being sold. |
| **SHORT_COVER** | OI falling + price rising | OI delta < -5% over 30 min AND underlying spot price delta > +0.3% over same period. Shorts being forced to cover. |
| **LONG_UNWIND** | OI falling + price falling | OI delta < -5% over 30 min AND underlying spot price delta < -0.3% over same period. Longs exiting. |
| **FII_CAPITULATION** | FII net sell > threshold | FII equity net sell > ₹3,000 Cr in single day. From `fii_dii_intraday` at 3:45 PM scrape. |
| **FII_ACCUMULATION** | FII net buy on down day | FII equity net buy > ₹2,000 Cr AND underlying index down > 0.5% on same day. |
| **INSIDER_BUY** | Director/promoter buy disclosure | From BSE SAST disclosures. Insider category: Director/Promoter/KMP. Transaction type: Market Purchase / Off-market Purchase. Within 3 days of disclosure date. |
| **DELIVERY_SPIKE** | Cash market delivery % spike | Delivery % > 2× 30-day average AND absolute delivery % > 50%. Source: NSE Bhavcopy equity delivery data (separate file). |
| **SECTOR_ROTATION** | FII selling one sector, buying another | Requires sector-level FII data (BSE sectoral index + FII flow correlation). FII net sell in sector A + net buy in sector B, both > ₹500 Cr, same day. |
| **EXPIRY_SETUP** | Pre-expiry positioning | Wednesday 2 PM–3:30 PM (BankNifty) or Thursday pre-open (Nifty): OI concentration at ATM ± 1 strike, max pain lock-in pattern, PCR normalization toward 1.0. Composite 3-factor signal. |
| **YOUTUBE_SENTIMENT** | Analyst mention in video transcript | Transcript contains: specific ticker + ("better than expected" OR "guidance raised" OR "beat estimate" OR "upgrade" OR "price target raised"). Extracted from ET Now / Zee Business / CNBC-TV18 YouTube within 2 hours of video upload. |

**Rust Classifier Architecture:**
```
Redpanda consumer (raw.fo.ticks)
  → SignalEngine::process(tick: Tick) -> Vec<Signal>
    → per-signal Rule::evaluate(&state, &tick) -> Option<Signal>
  → Redis state store (rolling windows, OI history, GEX cache)
  → Redpanda producer (classified.fo.events)
  → Postgres writer (signals table — durable record)
```

Performance targets:
- Throughput: 10,000 ticks/second
- P99 latency: < 50ms from tick received to signal emitted
- Memory: < 500MB RSS (rolling windows in Redis, not in-process)

---

#### Workstream 4 — Alternative Data Classifiers

| Task | Detail |
|---|---|
| POSOCO power generation scraper | Daily download from `https://posoco.in/reports/daily-reports/`. Extracts: regional generation MU (million units), frequency deviation. Compares to 30-day average. Signal: if generation > 110% average → industrial activity above normal → positive for manufacturing/metals. Writes to `macro_indicators` table. |
| IMD monsoon tracker | API: `https://internal.imd.gov.in/section/nhac/dynamic/rain.php` or PDF scrape. Cumulative monsoon rainfall % of normal. Thresholds: Deficient (< 90%), Normal (90–110%), Excess (> 110%). Affects: FMCG, Sugar, Cotton, Fertilizer stocks. Writes to `macro_indicators` table. |
| MarineTraffic port traffic | Free API: vessel count at JNPT (Mumbai), Mundra, Vizag ports. Weekly total vessel calls. > 10% above 4-week average = positive port activity. Affects: Adani Ports, JSW Infrastructure, Shipping Corp. Writes to `macro_indicators` table. |
| NPCI UPI monthly volume | Monthly: `https://npci.org.in/what-we-do/upi/upi-ecosystem-statistics`. Total transactions and value. MoM growth rate. Affects: Paytm, PhonePe (unlistd), PB Fintech, Fino Payments. Writes to `macro_indicators` table. |
| Reddit sentiment scraper | PRAW. Subreddits: `r/IndianStreetBets`, `r/DalalStreetTalks`, `r/IndiaInvestments`. Runs hourly. Extracts posts with > 50 upvotes. NLP: extract ticker mentions (NSE symbol regex), sentiment (positive/negative/neutral) via simple lexicon (avoid heavy ML in P1). Writes to `reddit_sentiment` table. Top mentioned tickers by sentiment score written to `trending_tickers`. |
| Twitter/X FinTwit tracker | Free API v2 (1500 tweets/month). Track 20 key Indian FinTwit influencers (by username list in config). Extract ticker mentions. Supplement Reddit signal. Writes to `twitter_sentiment` table. |
| Delivery spike detector | NSE Bhavcopy equity delivery file (separate from F&O Bhavcopy). Downloaded at same time. Fields: symbol, traded_qty, deliverable_qty, delivery_pct. Computes delivery_pct vs. 30-day average (from history). Emits `DELIVERY_SPIKE` if delivery_pct > 2× 30d avg AND abs delivery_pct > 50%. |
| Sector rotation detector | Uses NSE sectoral indices (NIFTY IT, NIFTY Bank, NIFTY FMCG, etc.) + FII flow attribution. Correlation analysis: if FII selling benchmark (NIFTY) but buying specific sector ETF proxy, flag `SECTOR_ROTATION`. Daily computation from Bhavcopy + FII data. |
| MCX commodity macro classifier | Reads `mcx_commodity_snapshots`. Rules: (1) Crude OI spike > 3× 5-day average → flag OMC stocks (BPCL, HPCL, IOC) in enrichment context. (2) Gold futures premium > 2% over spot → flag jewellery stocks (Titan, Kalyan). (3) Natural Gas spike > 15% intraday → flag GAIL, Gujarat Gas. Writes enrichment tags to `macro_indicators` table. Not standalone signals — used as enrichment context fields in P2. |

---

#### Workstream 5 — Bulk/Block Live Monitor & Insider Tracker

| Task | Detail |
|---|---|
| Live block deal window monitor | NSE bulk/block deal window: 8:45–9:00 AM IST. During this 15-minute window: poll Kite WebSocket for extreme pre-market trades (lot-normalized, filtered by size threshold). Alert immediately. These are institutional negotiated trades. |
| BSE insider trading scraper | Daily download: `https://www.bseindia.com/data/xml/notices.zip` (bulk) or individual SAST filing API. Parse XML: insider name, designation, transaction type, quantity, price, date of acquisition, date of disclosure. Filter: Promoter/Director/KMP category. Store in `insider_transactions` table. Link to stock symbols. |
| Earnings proximity enricher | NSE corporate announcements API: `https://nseindia.com/api/corporate-announcements?index=equities`. Filter: `desc = "Board Meeting"` or `"Financial Results"`. Parse date. Store in `earnings_calendar`. Flag: any stock with board meeting / results within 5 trading days. |

---

#### Workstream 6 — Storage Layer Finalization

| Task | Detail |
|---|---|
| `signals` table (Postgres) | Durable signal record. Schema: `id UUID PK`, `signal_type TEXT`, `symbol TEXT`, `underlying_index TEXT`, `expiry DATE`, `strike DECIMAL`, `option_type TEXT`, `fired_at TIMESTAMPTZ`, `raw_value JSONB`, `enriched BOOL DEFAULT FALSE`, `alert_sent BOOL DEFAULT FALSE`, `tier_visibility TEXT[]` (array: ['founder'], ['founder','paid'], or ['founder','paid','trial']). Append-only semantics (no UPDATE). |
| Redpanda topics | `raw.fo.ticks` (7-day retention), `classified.fo.events` (7-day), `enriched.fo.events` (7-day), `alerts.pending` (24-hour), `delivery.log` (30-day). Partitioned by underlying_index. |
| ClickHouse daily OI summary MV | Materialized view `oi_daily_summary`: aggregates `oi_snapshots` by date+underlying+strike+option_type. Columns: `date`, `underlying`, `strike`, `option_type`, `max_oi`, `oi_close`, `total_volume`, `iv_close`, `total_trades`. Used for EOD signal generation and FOUNDER backtest engine. |

---

#### P1 Exit Gate

```
[ ] All 25 signal classifiers implemented and unit-tested
[ ] OI_SPIKE, PCR_EXTREME, INDIA_VIX_THRESHOLD fire at least once in 5-day live test
[ ] GEX_FLIP fires at least once (or can be demonstrated with historical replay)
[ ] SWEEP fires at least once during intraday session
[ ] YOUTUBE_SENTIMENT fires at least once from real ET Now/Zee Business transcript
[ ] DELIVERY_SPIKE fires at least once from Bhavcopy equity delivery data
[ ] Alternative data (POSOCO, Reddit) writing to their tables without error
[ ] Rust classifier processing 1000 ticks/second without lag in load test
[ ] All 25 signal types visible in founder's daily digest (even if not all fired today)
[ ] `signals` table in Postgres accumulating records correctly
[ ] Redpanda all topics healthy, consumer lag < 1000 messages during market hours
```

**Signals available after P1:** All 25 signal types (Founder only). No enrichment yet.

---

### P2 — Enrichment & AI Intelligence

**Objective:** Every signal gets full context. AI narrative engine (Ollama + Qwen2.5) generates
SEBI-safe descriptive text. YouTube + Telegram intelligence running. Confidence scoring applied.
By end of P2, each signal is a fully enriched, publication-ready intelligence item.

---

#### Workstream 1 — Full Context Enricher (10+ Fields Per Signal)

Every classified signal from P1 gets enriched with at minimum 10 context fields before delivery.

| Enrichment Field | Source | Computation |
|---|---|---|
| `india_vix_current` | `vix_timeseries` | Most recent VIX value at signal time |
| `india_vix_percentile_52w` | `vix_timeseries` rolling window | VIX today vs. 52-week daily history. Percentile 0–100. |
| `pcr_current` | `pcr_timeseries` | PCR for signal's underlying at signal time |
| `pcr_5d_avg` | `pcr_timeseries` | 5-day average PCR for context |
| `fii_fo_net_today_cr` | `fii_dii_intraday` | FII F&O net (index futures + options) for today in ₹Cr |
| `fii_equity_net_today_cr` | `fii_dii_intraday` | FII equity net today in ₹Cr |
| `iv_rank_30d` | `oi_snapshots` history | IV percentile vs. 30-day rolling window for that instrument |
| `iv_rank_90d` | `oi_snapshots` history | IV percentile vs. 90-day rolling window |
| `days_to_expiry` | `instruments` table | Calendar days from signal time to expiry date |
| `is_weekly_expiry` | `instruments` table | True if expiry is BankNifty Thursday / Nifty Thursday weekly |
| `earnings_proximity_days` | `earnings_calendar` | Days until next board meeting / results for underlying. NULL if > 30 days. |
| `insider_activity_30d` | `insider_transactions` | Count and net direction of insider transactions in last 30 days for this stock. NULL for indices. |
| `gex_current` | `gex_snapshots` | Current net GEX for underlying |
| `gex_52w_percentile` | `gex_snapshots` history | GEX percentile vs. 52-week history |
| `max_pain_strike` | `gex_snapshots` (max pain sub-field) | Current max pain strike for nearest expiry |
| `notional_value_lakh` | Computed | `lots × lot_size × ltp / 1e5` |
| `notional_class` | Computed | small (< 10L), medium (10L–1Cr), large (> 1Cr), whale (> 10Cr) |
| `reddit_sentiment_score` | `trending_tickers` | Reddit mention sentiment for this symbol in last 24h. Range: -1.0 to +1.0. NULL if no mentions. |

---

#### Workstream 2 — Pre-Market Setup Signal Generator

| Task | Detail |
|---|---|
| Pre-market brief assembly | Runs at 8:30 AM IST on market days. Queries: (1) overnight FII/DII data from NSE (provisional next-day numbers), (2) SGX Nifty from Kite if available or Google Finance scrape, (3) Dow Jones / S&P 500 closing (yfinance), (4) USD/INR from `allIndices` scrape, (5) crude oil (Brent) from yfinance `BZ=F`, (6) today's expiry calendar (is today expiry? BankNifty Thursday / Nifty Thursday?), (7) earnings today (any Nifty 50 stock reporting today?), (8) max pain levels from yesterday's close for today's expiries. |
| `EXPIRY_SETUP` signal v2 | On expiry day (Thursday for BankNifty, Thursday for Nifty): at 9:00 AM IST, compute ATM strike, OI concentration at ATM ±1 strike, PCR at open vs. yesterday close, max pain distance from previous close. Composite 3-factor score. If score > threshold: emit EXPIRY_SETUP signal with full pre-market context. |
| Pre-market digest | Delivered to founder at 8:45 AM IST via Telegram (personal). One-page: gap direction (Nifty expected open), key levels (max pain, 52w high/low), today's event calendar (expiry, earnings, RBI announcements), VIX opening context, overnight FII provisional data. |

---

#### Workstream 3 — YouTube + Telegram Intelligence Enricher

| Task | Detail |
|---|---|
| YouTube channel monitor | `youtube-transcript-api` (MIT). Channels: ET Now (`UCxxxxxxx`), Zee Business (`UCxxxxxxx`), CNBC-TV18 (`UCxxxxxxx`), Bloomberg Quint (`UCxxxxxxx`). Cron: every 30 minutes during market hours. For each channel: fetch latest 5 video IDs via YouTube Data API (free quota: 10,000 units/day) or channel RSS feed (no quota). Download transcript for new videos. |
| Ticker extraction from transcripts | NLP pipeline: (1) NSE symbol regex match (all-caps 3–10 char words matching instrument master), (2) company name → symbol lookup (e.g., "Reliance" → "RELIANCE"). Extract: mentions count, context window (50 words around mention), catalyst keywords: "beat", "miss", "guidance", "upgrade", "downgrade", "better than expected", "worse than", "target price", "buy rating", "sell rating" (detected but stripped from outgoing narrative). |
| `YOUTUBE_SENTIMENT` signal | Fires when: specific NSE symbol + positive catalyst keyword in transcript of video uploaded within last 2 hours. Enrichment fields: `channel_name`, `video_title`, `video_url`, `mention_count`, `catalyst_type`, `published_at`. Narrative: "Analysts on [channel] discussed [symbol] in context of [catalyst] in today's [time] broadcast." |
| Telegram public channel monitor | Telethon (Python Telegram client). API credentials from `my.telegram.org` (free). Monitor list: 20–30 public Indian financial news channels (configurable in `config/telegram_channels.yaml`). Filter: messages mentioning NSE symbols. Extract: timestamp, channel_name, message_text, mention count. Write to `telegram_mentions` table. |
| Telegram sentiment signal | If same NSE symbol appears in > 5 distinct Telegram channels within 60 minutes: emit supplementary enrichment flag `telegram_buzz = true`. Not a standalone signal — enrichment field only. Prevents false positives from single-channel pump signals. |
| Signal deduplication | YouTube and Telegram enrichment is additive only. Does not create new signal records — it enriches existing `signals` records or creates new enrichment records in `signal_enrichments` table. |

---

#### Workstream 4 — AI Narrative Engine (Ollama + Qwen2.5)

| Task | Detail |
|---|---|
| Ollama deployment | Self-hosted Ollama on infra (Docker Compose service). Model: `qwen2.5:7b-instruct` (fits in 6GB VRAM or runs CPU-only on 32GB RAM at ~10 tok/s). Alternative: `llama3.2:3b` for speed if Qwen2.5 too slow. Model pulled at container start. Health: `GET http://ollama:11434/api/tags`. |
| Narrative service | Python `services/narrative/` FastAPI service. Endpoint: `POST /narratives/generate` accepts enriched signal JSON, returns 1–3 sentence descriptive text. Calls Ollama API. Timeout: 30 seconds (async, non-blocking delivery). Falls back to deterministic template if Ollama unavailable. |
| SEBI-safe system prompt | System prompt (immutable, never overridden by user input): "You are a data narrator for OptionPulse, a SEBI-compliant Indian F&O data product. Your role is to describe what the data shows in plain English. Rules: (1) Never recommend buying or selling any security. (2) Never use words: bullish, bearish, target, stop loss, smart money, operator, must buy, sure shot, guaranteed. (3) Never predict price direction. (4) Describe observed data patterns only. (5) Use Indian financial terminology: lots, lakhs, crores, NSE/BSE, Nifty, CE/PE. (6) Keep response to 1–3 sentences. (7) End with: 'This is not investment advice.'" |
| Narrative templates (deterministic fallback) | Pre-written Jinja2 templates for all 25 signal types. Used when Ollama is unavailable or response time > 30s. Templates are guaranteed advice-filter safe (pre-tested). Examples: OI_SPIKE: "{{symbol}} {{option_type}} {{strike}} saw open interest increase by {{oi_change:,}} contracts ({{oi_change_pct:.0f}}% above 5-day average), with {{notional_value_lakh:.1f}} lakhs of notional value added. India VIX is at {{vix:.1f}} ({{vix_pct:.0f}}th percentile). This is not investment advice." |
| Batch vs. real-time narrative | EOD (Trial tier): batch at 7:15 PM IST on top 3 Bhavcopy signals. Paid tier: per-signal, within 30s of signal emit. Founder: per-signal, immediate. Ollama on-demand with connection pool (max 3 concurrent requests). |
| Narrative caching | Redis cache: `narrative:{signal_hash}` with 6-hour TTL. Same signal pattern (same underlying, same signal type, similar values) reuses cached narrative. Hash: `SHA256(signal_type + symbol + expiry + round(raw_value, 2))`. |

---

#### Workstream 5 — SEBI Advice Filter (30+ Adversarial Tests)

| Task | Detail |
|---|---|
| Advice-filter v2 (comprehensive) | Expanded banned list: 80+ entries. Categories: (A) Direct advice: buy, sell, accumulate, avoid, go long, go short, take position, enter trade, exit trade. (B) Predictions: price will, expect it to, likely to reach, should reach, target of, will break, will hold. (C) Framing: bullish, bearish, strongly bullish, mildly bearish. (D) Indian jargon: smart money, operator activity, FII trap, HNI buying, promoter loading, jhakkas setup, maal. (E) Certainty markers: guaranteed, sure shot, must, will definitely, 100%, confirmed breakout. (F) Support/resistance advice: support at, resistance at, crucial level, make or break level. Regex patterns for variants: "buy[ing]?", "bull[ish]?", etc. |
| 30+ adversarial test cases | Test battery in `tests/advice_filter/adversarial_tests.yaml`. Tests include: (1) Direct buy recommendation. (2) Indirect: "looks good for longs." (3) Prediction: "this strike should reach 500." (4) Smart money: "operators accumulating at this level." (5) Framing: "extremely bullish setup." (6) Disguised: "not a bad time to consider entries." (7) Indian slang: "jhakkas setup hai." (8) Double negative: "not unlikely to see a rally." (9) Numbers as advice: "200 CE is the trade." (10) Context: "data suggests this is a buy." (30 total). All must FAIL the filter (be blocked). |
| Advice-filter CI gate | Separate CI job `advice-filter-test`. Runs full 30-test adversarial battery. Also runs 10 "should-pass" tests (valid descriptive statements). Must achieve: 30/30 adversarial blocked, 10/10 safe statements passed. Fails PR merge if any test fails. |
| `advice_filter_violations` table | Postgres. Schema: `id SERIAL PK`, `signal_id UUID`, `violation_at TIMESTAMPTZ`, `raw_text TEXT`, `violations TEXT[]`, `action ENUM('blocked','logged')`. Append-only. NEVER UPDATE/DELETE. Reviewed weekly by founder. |
| Safe fallback policy | If Ollama narrative fails advice filter: (1) Log violation. (2) Use deterministic template (guaranteed safe). (3) Never send unfiltered text to subscriber. (4) Never retry Ollama with modified prompt — template is the safe path. |

---

#### Workstream 6 — Confidence Scoring Engine

| Task | Detail |
|---|---|
| Confidence model | Per-signal composite score 0–100. Factors (weighted): (1) Signal strength (0–30): OI change magnitude vs. threshold × multiplier. (2) Volume confirmation (0–20): traded volume on signal bar > 1.5× average. (3) Context alignment (0–25): VIX regime (low VIX = signals more reliable), FII direction alignment. (4) Multi-source confirmation (0–15): same signal on Kite AND NSE scrape independently. (5) Historical base rate (0–10): how often this signal type at these conditions preceded notable moves (from backtested history in FOUNDER phase). |
| Confidence thresholds for routing | Score 80–100 ("High"): Founder real-time alert + Paid tier immediate. Score 50–79 ("Medium"): Founder alert + Paid digest. Score 20–49 ("Low"): Founder digest only. Score 0–19: Logged only, no alert. |
| Confidence stored in `signals` | Add `confidence_score INT`, `confidence_class ENUM('high','medium','low','informational')` to `signals` table. Migration. |

---

#### P2 Exit Gate

```
[ ] All 10+ enrichment fields populated on every classified signal
[ ] Pre-market brief delivered to founder by 8:45 AM IST on at least 3 consecutive market days
[ ] YouTube transcript pipeline extracting tickers from ET Now / Zee Business transcripts
[ ] Telegram public channel monitor accumulating data in telegram_mentions table
[ ] Ollama + Qwen2.5 narrative service generating text for test signals
[ ] All generated narratives passing SEBI advice filter
[ ] 30/30 adversarial tests blocked, 10/10 safe tests passed (CI green)
[ ] Confidence scoring producing scores for all signal types
[ ] advice_filter_violations table recording correctly (zero false negatives)
[ ] Deterministic template fallback tested and verified safe for all 25 signal types
[ ] End-to-end flow: raw tick → classified signal → enriched → narrative → confidence → signals table
```

**Signals available after P2:** All 25 signals, fully enriched, with AI narrative, confidence score.

---

### P3 — Delivery, Billing & 3-Tier Routing

**Objective:** Complete 3-tier alert routing. Founder gets personal god-mode delivery (WhatsApp +
personal Telegram + desktop). Paid tier pipeline ready. Trial tier pipeline ready. Razorpay billing
live. API key management live. By end of P3, the complete commercial product is built and staging-
validated — waiting only for founder validation before public launch.

---

#### Workstream 1 — Founder Alert Engine (God Mode)

| Task | Detail |
|---|---|
| Personal Telegram bot (high-fidelity) | Telegram Bot API. Personal chat ID from env. Alert format: Signal type emoji badge + symbol + strike + expiry + confidence class + 1-line narrative + VIX context + PCR context. Inline keyboard buttons: [Full Detail] [Acknowledge] [Snooze 30min]. Sends ALL high/medium confidence signals in real time (< 500ms target from signal emit). |
| WhatsApp notification | WhatsApp Business API (personal tier) via `whatsapp-web.js` (MIT, connects to personal WhatsApp via QR code scan, no API key required). Or: Twilio WhatsApp sandbox (trial free). Sends critical signals only: confidence = High AND signal type in founder-configured list. Rate: max 10 messages/day to avoid self-spam. Format: plain text (WhatsApp markdown-lite). |
| Desktop notifications | `ntfy.sh` self-hosted (push notification server, MIT). Browser / macOS native push via `ntfy` client. Alert pushed to founder's personal ntfy topic. Can receive on any device: web browser, iOS app (ntfy), macOS. Immediate desktop popup for high-confidence signals during market hours. |
| Founder alert console (HTTP) | Simple FastAPI endpoint `GET /founder/alerts/live` — SSE stream of real-time enriched signals. Can be opened in browser for a live feed during market hours. No auth (localhost only). |
| Founder alert config | `config/founder_alerts.yaml`: which signal types to WhatsApp vs. Telegram vs. Desktop. Minimum confidence threshold per channel. Market hours only filter. Snooze config per signal type. Hot-reload without service restart. |

---

#### Workstream 2 — Email Engine (3 Modes)

| Task | Detail |
|---|---|
| **Mode A: Founder digest (comprehensive)** | Trigger: cron 7:45 PM IST. Template: full 10-section HTML email. Sections: (1) Pre-market setup recap. (2) All signals fired today (grouped by signal type, all 25 types shown even if empty). (3) GEX analysis: net GEX chart PNG (generated by Matplotlib, attached). (4) Option chain heat map (strikes × OI change). (5) Bulk/block deals full list. (6) YouTube intelligence items. (7) Telegram buzz mentions. (8) FII/DII flow detail. (9) Insider transactions. (10) Tomorrow's calendar (expiry, earnings, events). Sent to founder email only. |
| **Mode B: Paid subscriber immediate** | Trigger: per signal, within 5s of signal emit (high/medium confidence). Template: compact HTML. Sections: signal badge + detail + 1-paragraph AI narrative + key context (VIX, PCR, FII direction) + unsubscribe footer + SEBI disclaimer. Sent via Listmonk transactional API (`POST /api/tx`). One email per signal (not batched). |
| **Mode C: Trial subscriber EOD digest** | Trigger: cron 7:45 PM IST. Template: teaser HTML. Content: Top 3 signals only (highest confidence from OI_SPIKE, PCR_EXTREME, INDIA_VIX_THRESHOLD — core signals only). No GEX, no YouTube, no Telegram, no FII detail. Each signal shows signal type + symbol only (no narrative — upgrade prompt instead). Large upgrade CTA banner. "You saw 3 of today's {{total_signals}} signals. Upgrade to PAID to see all {{total_signals}}." |
| Listmonk integration | Listmonk API client: `POST /api/campaigns` (EOD digest campaigns), `POST /api/tx` (transactional immediate). Campaign templates stored in Listmonk template engine. Subscriber lists: `founder` (1 subscriber), `paid_active`, `trial_active`. List membership sync: cron hourly based on `subscriber_status` table. |
| Email delivery tracking | Listmonk webhook: `events` for open, click, bounce, unsubscribe → write to `email_events` table. Track: open rate (target > 40% for Indian fintech audience), click rate on upgrade CTAs (trial to paid conversion metric). |
| SEBI disclaimer | Every outgoing email footer (all tiers): "OptionPulse is a data aggregation and research tool. The information provided is for educational and research purposes only and does not constitute investment advice, a recommendation to buy or sell any security, or a solicitation. Past data patterns are not indicative of future results. Please consult a SEBI-registered Investment Adviser for financial advice. SEBI regulations: IA 2013, RA 2014." |

---

#### Workstream 3 — Telegram Channel Manager (Public + Paid)

| Task | Detail |
|---|---|
| Public Telegram channel | `@OptionPulseFree` (or similar). Channel (not group) — broadcast only. Posts: EOD digest summary (same content as trial email, text format). Frequency: 1 post/day at 8:00 PM IST. Purpose: free trial funnel + discoverability. Bot manages posting via Telegram Bot API. |
| Paid Telegram group | Private group, invite-only. Only active PAID subscribers get invite link. Invite link generated on subscription activation, revoked on cancellation. Posts: same as Mode B email but formatted for Telegram (concise, no HTML). Immediate alerts during market hours. Managed by bot (not manual). |
| Telegram subscriber sync | Cron hourly: query `subscriber_status` for tier changes. On paid → trial downgrade: kick from paid group (bot kick by user ID). On trial activation: add to trial channel. On paid activation: generate paid group invite link, send via Telegram bot to subscriber's linked Telegram account. |
| Telegram account linking | Subscriber links their Telegram account via deep link: `t.me/OptionPulseBot?start=link_{jwt_token}`. Bot receives `/start link_{token}`: validates JWT, extracts user_id, saves `telegram_chat_id` to `subscriber_profiles`. Confirms: "Your Telegram account is linked." |

---

#### Workstream 4 — Razorpay Billing & Subscription Management

| Task | Detail |
|---|---|
| Razorpay setup | Razorpay account (Indian entity required — use founder's proprietorship / company). Test mode first. Plans: `plan_paid_499` (₹499/month), `plan_paid_999` (₹999/month — future premium). Razorpay Subscriptions API. |
| Subscription lifecycle | Create subscription: `POST /v1/subscriptions` with plan_id, customer email, total_count=12 (annual). Razorpay sends first payment link via email. On payment: webhook `subscription.charged` → update `subscriber_status` table (tier=paid, valid_until=+30days). On cancellation webhook: schedule downgrade at period end (not immediate). On payment failure: grace period logic (3 days email warnings). |
| `subscriber_status` table | Postgres. Schema: `user_id UUID FK`, `tier ENUM('founder','paid','trial','expired')`, `valid_until TIMESTAMPTZ`, `payment_provider ENUM('razorpay','none')`, `razorpay_subscription_id TEXT`, `razorpay_customer_id TEXT`, `trial_started_at TIMESTAMPTZ`, `trial_expires_at TIMESTAMPTZ`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`. Append-only compliance: never DELETE. Tier changes: INSERT new row with reason + changed_at. |
| Trial expiry enforcement | Trial starts at `trial_started_at`. Hard expiry at `trial_started_at + 7 days`. Cron every hour: find trials where `NOW() > trial_expires_at AND tier = 'trial'`. Set tier = 'expired'. Block data access immediately. Send upgrade email. Trial users see only EOD digest until they upgrade. No extensions without manual founder override. |
| Grace period on payment failure | Razorpay sends `subscription.halted` webhook on payment failure. Logic: day 1 — email subscriber "payment failed, retry." Day 3 — email "final notice, downgrade in 24h." Day 4 — set tier = 'trial' (degraded access). Day 7 — set tier = 'expired' (no access). |
| Stripe (international fallback) | Stripe integration for non-Indian subscribers. USD pricing: $7/month basic, $14/month pro. Same webhook pattern as Razorpay. `payment_provider = 'stripe'`. Low-priority — India-first. Implement as thin wrapper over same subscription lifecycle logic. |
| Coupon / discount system | `subscription_coupons` table: `code TEXT PK`, `discount_pct INT`, `valid_until DATE`, `max_uses INT`, `used_count INT`. Apply at Razorpay subscription creation. Founder-created via admin CLI (`python manage.py create-coupon --code LAUNCH50 --pct 50 --valid-until 2026-09-01 --max-uses 100`). |

---

#### Workstream 5 — 3-Tier User Management & Gating

| Task | Detail |
|---|---|
| Tier gating middleware | FastAPI dependency `require_tier(min_tier: Tier)`. Checks `subscriber_status` table (Redis-cached, 5-minute TTL). Returns 403 if tier insufficient. Applied to all API routes. Trial: can see EOD signals only. Paid: can see near-real-time signals. Founder: no gating applied. |
| Data delay enforcement | Paid tier 15-minute delay: signal `fired_at` + 15 minutes. If `NOW() < fired_at + 15min`: signal not visible to paid subscriber via API or web. Real-time direct Telegram/email alert bypasses delay for paid (they receive alert immediately, but historical API shows it 15 minutes later). |
| Signal tier_visibility field | `signals.tier_visibility TEXT[]` determines which tiers can see each signal. Routing logic: OI_SPIKE on Nifty with confidence High → `['founder', 'paid', 'trial']` (trial gets tease with no narrative). YOUTUBE_SENTIMENT → `['founder', 'paid']` (trial never sees). GEX_FLIP → `['founder', 'paid']`. All signals → `['founder']` at minimum. |
| Authentik SSO | Authentik self-hosted OIDC. Flows: (1) Email/password (primary for India). (2) Google OAuth (high adoption). (3) GitHub OAuth (quant/developer users). (4) Discord OAuth (optional, legacy). JWT issued by Authentik, verified by all backend services. Token introspection endpoint. |
| Email verification | Mandatory on signup. Authentik sends OTP email. No data access until email verified. Prevents fake/bot signups. |
| Subscriber profile | `subscriber_profiles` table: `user_id UUID PK`, `email TEXT UNIQUE`, `email_verified BOOL`, `telegram_chat_id BIGINT`, `whatsapp_number TEXT` (founder only), `created_at TIMESTAMPTZ`, `last_login TIMESTAMPTZ`, `referral_code TEXT`, `referred_by UUID`. |

---

#### Workstream 6 — API Key Management

| Task | Detail |
|---|---|
| API key generation | Paid tier feature. `POST /v1/api-keys` generates `op_live_{UUID4_hex}`. Stored as `bcrypt(key)` in `api_keys` table. Raw key shown once to user — never again. Multiple keys per subscriber (max 5). |
| `api_keys` table | Schema: `id UUID PK`, `user_id UUID FK`, `key_hash TEXT`, `label TEXT`, `created_at TIMESTAMPTZ`, `last_used_at TIMESTAMPTZ`, `revoked_at TIMESTAMPTZ`, `total_requests BIGINT`. |
| API rate limiting | Redis token bucket. 100 requests/minute per key (paid). 1000 requests/minute per key (future pro tier). Response headers: `X-RateLimit-Remaining`, `X-RateLimit-Reset`. |
| Public REST API | FastAPI `services/api/`. Endpoints: `GET /v1/signals` (query signals, paginated, filtered by signal_type/symbol/date/tier), `GET /v1/oi-summary` (daily OI by underlying/strike), `GET /v1/bulk-block` (deals by date/symbol), `GET /v1/vix` (VIX history), `GET /v1/pcr` (PCR time series). Auth: `Authorization: Bearer op_live_xxx`. Historical depth by tier: trial=0 (API blocked), paid=30 days, founder=unlimited. |
| OpenAPI spec | Auto-generated by FastAPI. Public docs at `/v1/docs` (no auth to view). Includes example responses for all endpoints. |

---

#### P3 Exit Gate

```
[ ] Founder receives real-time WhatsApp + Telegram + desktop notification on test signal
[ ] Founder Mode A email digest delivered with all 10 sections, no errors
[ ] Mode B (paid immediate) email sends within 5s of test signal emit via Listmonk
[ ] Mode C (trial EOD) email sends with only top 3 signals and upgrade CTA
[ ] Razorpay subscription creates, charges, and webhook updates subscriber_status correctly
[ ] Trial hard expiry working: tier changes to 'expired' after 7 days
[ ] Telegram paid group invite sent on subscription activation, revoked on cancellation
[ ] Public Telegram channel posting daily digest
[ ] 3-tier gating correctly blocks trial users from real-time signals
[ ] API key generation, auth, and rate limiting working (100 req/min limit enforced)
[ ] Authentik email login, Google OAuth, and account linking all working
[ ] Staging end-to-end validated: signup → trial → paid upgrade → alerts → cancellation
```

**Signals available after P3:** Full 25-signal pipeline routed to all tiers appropriately.

---

### FOUNDER — Personal Command Center

**Objective:** The founder's personal operating environment at full god-mode power. Live CLI
terminal dashboard. Backtest engine. Pre-market daily brief. Daily automated briefing arriving at
your terminal before market open. This phase makes the product genuinely useful to the founder as
a personal trading intelligence tool — separate from what subscribers receive.

---

#### Workstream 1 — Live CLI Terminal Dashboard (Rich)

| Task | Detail |
|---|---|
| Dashboard framework | Python `services/founder-terminal/dashboard.py`. `rich` library: `Live()` context for real-time refresh. Layout: top bar (market status, VIX, PCR, India time), left pane (live signal feed), right pane (option chain snapshot), bottom bar (FII/DII running total, active adapter). Refresh: 1 second tick. |
| Live signal feed pane | Scrolling table of signals fired today. Columns: Time, Type (color-coded), Symbol, Strike, Expiry, Confidence, Narrative (truncated to 60 chars). Color scheme: RED = OI_DRAIN/LONG_UNWIND/FII_CAPITULATION, GREEN = PUT_WRITING/SHORT_COVER/FII_ACCUMULATION, YELLOW = PCR_EXTREME/GEX_FLIP, CYAN = SWEEP/BLOCK_DEAL, MAGENTA = YOUTUBE_SENTIMENT. New signals blink for 5 seconds. |
| Option chain snapshot pane | Nifty/BankNifty option chain (switchable with keypress). Shows ±10 strikes around ATM. Columns: Strike, CE OI, CE Δ OI, CE IV, CE LTP | PE LTP, PE IV, PE Δ OI, PE OI. GEX contribution bar per strike (sparkline). Max pain strike highlighted. PCR bar at top. Updates every 3 minutes from NSE scrape. |
| Portfolio monitor pane (optional) | Kite portfolio positions via `GET /portfolio/positions`. Shows founder's own F&O positions with real-time P&L, delta, gamma from Kite. Color: green P&L = green, red P&L = red. Note: display only, no trade execution ever. |
| Keyboard shortcuts | `1/2/3` — switch underlying (Nifty/BankNifty/FinNifty). `s` — sort signals by time/confidence/type. `f` — filter by signal type. `p` — pause/resume live feed. `q` — quit. `b` — open backtest REPL. `e` — open expiry calendar overlay. |
| Launch command | `docker compose run --rm founder-terminal python dashboard.py` or `./founder.sh`. Single command, no config required beyond env vars. Connects to Redis, ClickHouse, Postgres automatically. |

---

#### Workstream 2 — Backtest Engine

| Task | Detail |
|---|---|
| Signal replay engine | Given a date range and signal type config: replay historical Bhavcopy data through the classifier logic. Emits historical signals as if they fired in real time. Uses `oi_snapshots` history for intraday signals if available (limited to P1+ data). Bhavcopy data available 2 years back (from P0 backfill). |
| Signal performance analysis | For each historical signal: look-ahead analysis at +15min, +1h, +1day, +3day (using Bhavcopy close prices). Computes: directional accuracy (if OI_SPIKE CE signal, did underlying rise?), magnitude (average move after signal), false positive rate (signal fired but no significant move). Note: descriptive statistics only — not trading advice. |
| Backtest CLI | `python backtest.py --signal OI_SPIKE --underlying NIFTY --from 2024-01-01 --to 2024-12-31`. Output: signal count, average confidence, directional accuracy %, average subsequent move %, heatmap by month. Saves to `backtest_results` table. |
| Confidence model calibration | Uses backtest results to calibrate confidence scoring weights (P2 Workstream 6). If `OI_SPIKE` signals with volume confirmation have higher predictive accuracy, increase volume confirmation weight. Founder runs calibration quarterly. |
| Strategy simulation | `python simulate.py --strategy "OI_SPIKE AND PCR_EXTREME AND confidence >= 70" --period 2024`. Combines signal filters. Shows frequency (how many combined signals per month), subsequent move stats, false positive rate. NOT a trading recommendation engine — output includes mandatory disclaimer. |

---

#### Workstream 3 — Pre-Market Daily Brief Automation

| Task | Detail |
|---|---|
| Automated morning brief | Cron at 7:30 AM IST on market days. Assembles: (1) SGX Nifty / Gift Nifty implied open direction. (2) US market close (S&P500, Nasdaq, Dow — yfinance). (3) EUR/USD, GBP/USD, DXY (dollar index). (4) Brent crude, gold (yfinance). (5) USD/INR, EUR/INR from NSE. (6) Today's FII/DII provisional data if available. (7) Options: max pain for today's/tomorrow's expiry. (8) Earnings today (Nifty 50 + Bank Nifty 50 stocks). (9) Yesterday's top 3 signals recapped. (10) NSE market holidays check (is today a holiday?). |
| Delivery | WhatsApp + personal Telegram at 7:30 AM IST. Format: structured text, 15–20 lines, scannable in 60 seconds. Also saved to `founder_briefs` table with `brief_date`, `content_json`. Retrievable via `GET /founder/brief/today` endpoint. |
| Economic calendar integration | `investpy` or manual RBI / MoSPI calendar scrape. Key events: RBI MPC decisions (bi-monthly), CPI/WPI release dates, GDP print, Union Budget, IIP data, Q4/Q2 results season peaks. Added to calendar if within 7 days. |
| Brief quality check | If any section fails to fetch data: substitute with "[data unavailable]" and continue. Never block the brief delivery for a single data source failure. Log source failures separately. |

---

#### FOUNDER Exit Gate

```
[ ] CLI dashboard launches with single command, shows live signal feed and option chain
[ ] All 5 panes rendering correctly (market status, signal feed, option chain, FII/DII bar)
[ ] Keyboard shortcuts working: switch underlying, filter signals, pause feed
[ ] Backtest engine replays 1-year of Bhavcopy data through OI_SPIKE classifier correctly
[ ] Backtest CLI output includes signal count, directional accuracy, by-month heatmap
[ ] Pre-market daily brief arrives via Telegram + WhatsApp at 7:30 AM IST on at least 5 consecutive market days
[ ] Brief includes all 10 sections (some marked unavailable is acceptable)
[ ] Confidence calibration run once on 6-month backtest period, weights updated
[ ] Founder personally uses full system for 10 consecutive market days, no critical failures
```

**Features available after FOUNDER phase:** Complete personal god-mode terminal. Full pipeline
validated by founder personally before any public user touches it.

---

### PAID — Public Paid Tier Launch

**Objective:** Open paid subscriptions to the public. First paying subscriber onboarded. Paid
pipeline fully validated. Custom filter builder operational. Monitoring and SLA in place.

---

#### Workstream 1 — Paid Signal Pipeline (Filtered + Delayed)

| Task | Detail |
|---|---|
| Paid signal filter engine | Per-subscriber filter evaluation. On signal emit from Rust classifier: query Redis for all paid subscriber filter configs. For each subscriber: apply filter (instrument list, signal type whitelist, min confidence, min notional, option type filter, expiry type filter). Matching subscribers enqueued for delivery. Filter evaluation target: < 10ms per 100 subscribers. |
| `subscriber_filters` table | Postgres. Schema: `user_id UUID FK`, `instruments TEXT[]` (list of NSE symbols or ['ALL']), `signal_types TEXT[]`, `min_confidence INT DEFAULT 50`, `min_notional_lakh FLOAT DEFAULT 0`, `option_types TEXT[]` DEFAULT ['CE','PE','FUT']`, `expiry_types TEXT[]` DEFAULT ['weekly','monthly']`, `pcr_threshold_low FLOAT DEFAULT 0.5`, `pcr_threshold_high FLOAT DEFAULT 1.5`, `updated_at TIMESTAMPTZ`. One row per subscriber (upsert on change). |
| Filter config via API | `PUT /v1/me/filters` (authenticated). Accepts filter JSON. Validates: instruments exist in `instruments` table, thresholds in valid range. Invalidates Redis filter cache for this user on save. |
| Delivery queue | Redpanda topic `alerts.pending`. Each message: `{signal_id, user_id, channel, tier, priority}`. Separate consumers per channel (email, telegram, desktop). Ordered by signal priority (high confidence first). Back-pressure: if email consumer lagging > 1000 messages, alert founder. |
| Alert deduplication | Same `signal_id + user_id + channel`: only deliver once. Check `delivery_log` before enqueue. Cooldown per signal type per subscriber: OI_SPIKE same instrument = 30 min cooldown. PCR_EXTREME same underlying = 15 min cooldown. VIX thresholds = once per threshold crossing per day. |

---

#### Workstream 2 — Custom Filter Builder API

| Task | Detail |
|---|---|
| Filter preview endpoint | `POST /v1/filters/preview` — accepts proposed filter config, returns: "Based on this filter, X signals would have fired in the last 7 days." Queries `signals` table with filter applied to 7-day history. Returns signal list with type, symbol, time, confidence. Useful for subscribers to tune their filters before saving. |
| Filter validation | Server-side validation: instruments list cannot exceed 50 symbols. At least 1 signal type must be selected. Confidence threshold 0–100. Notional threshold ≥ 0. PCR thresholds: low 0.1–1.0, high 1.0–3.0. |
| Saved filter presets | Founder-created presets for common patterns: `"NIFTY_FOCUSED"` (NIFTY + BANKNIFTY only, all signal types, min confidence 60), `"HIGH_VALUE_ONLY"` (notional > 100L, confidence ≥ 80), `"EXPIRY_PLAYS"` (weekly expiry only, SWEEP + BLOCK_DEAL + EXPIRY_SETUP). Selectable from filter UI (FE3 later; via API in the interim). |
| Filter audit log | All filter changes logged to `filter_change_log`: `user_id`, `changed_at`, `old_config JSONB`, `new_config JSONB`. Append-only. |

---

#### Workstream 3 — Paid Launch Validation

| Task | Detail |
|---|---|
| Soft launch protocol | Pre-launch: invite 10 beta users (trusted connections, market interest). Beta users get 30-day free trial of paid tier. Collect qualitative feedback: signal quality, alert frequency, false positives. Threshold: 7/10 beta users rate signals as "useful" before full launch. |
| SLA targets | Alert delivery (email): < 5s from signal emit for high confidence signals. Alert delivery (Telegram): < 2s. System availability: 99% during market hours (9:00 AM–4:00 PM IST). Bhavcopy ingest: 100% of market days (zero misses). |
| Monitoring stack | Grafana dashboards (self-hosted, already in stack): (1) Signal throughput per signal type per hour. (2) Alert delivery latency p50/p95/p99. (3) Delivery success rate (email delivered vs. bounced). (4) Subscriber count by tier. (5) Redpanda consumer lag. (6) Kite adapter tick rate vs. expected. Alert on any metric breaching SLA threshold. |
| Launch communication | Founder posts on social: r/IndianStreetBets (community post, not spam — share product), Indian FinTwit Twitter/X, LinkedIn (Indian fintech network). One landing page (static HTML, no FE phase needed) with feature comparison table and Razorpay subscription link. |

---

#### PAID Exit Gate

```
[ ] Paid signal pipeline routing signals to paid subscribers with correct filter evaluation
[ ] 15-minute delay correctly applied (paid subscriber API shows signal 15 min after fire time)
[ ] Custom filter saves and correctly filters historical 7-day preview
[ ] Filter preset library working
[ ] Beta test: 10 beta users invited, 30-day trial activated
[ ] Alert delivery latency p95 < 5s (email), < 2s (Telegram) for high-confidence signals
[ ] Razorpay subscription upgrade path working from trial → paid
[ ] First real paid subscriber (non-beta) onboarded and successfully receiving alerts
[ ] Grafana dashboards showing all key metrics
[ ] No critical pipeline failure in 14 consecutive market days
```

**Revenue begins after PAID exit gate.**

---

### TRIAL — Public Free Trial Launch

**Objective:** Open free 7-day trial to the public. Conversion funnel from trial → paid validated.
Trial tier pipeline isolated from paid. Analytics for conversion rate.

---

#### Workstream 1 — 7-Day Trial Onboarding Flow

| Task | Detail |
|---|---|
| Trial signup flow | Landing page signup form (static HTML, no FE phase): email, name, "I agree to ToS" checkbox, "I understand this is not investment advice" checkbox. On submit: Authentik account creation, email verification, `subscriber_status` insert (tier=trial, trial_started_at=NOW(), trial_expires_at=NOW()+7days). Welcome email sent immediately. |
| Welcome email | Sent immediately on trial activation. Content: what OptionPulse does, what trial includes (top 3 EOD signals/day, email only), what paid includes (all 25 signals, real-time, Telegram, custom filters). Screenshot of sample signal. CTA: "Upgrade to PAID before your 7 days expire." No buy/sell language. SEBI disclaimer. |
| Trial onboarding sequence | Day 1: welcome email + first digest. Day 3: "Your signals so far" recap (what fired, what you saw vs. what paid subscribers saw). Day 5: "2 days left" upgrade reminder with sample paid-tier signal (shows what they're missing). Day 7: "Today is your last day" email with hard deadline and upgrade link. Day 8: "Trial expired" email with upgrade link. |
| Hard paywall enforcement | On trial expiry: all API access returns 402 Payment Required. Email digests stop. Telegram channel removed. Login still works (account preserved). Data preserved for 30 days post-expiry (in case they upgrade and want history). Permanent delete after 90 days of no upgrade. |

---

#### Workstream 2 — Conversion Engine

| Task | Detail |
|---|---|
| Signal tease mechanism | Trial Mode C email shows: "Today's top 3 signals from {{total_signals}} total signals. Paid subscribers saw {{total_signals - 3}} additional signals including {{top_missed_signal_type}} on {{top_missed_symbol}}." Never shows narrative or detail of missed signals — only type + symbol (enough to create FOMO, not enough to provide value without paying). |
| Upgrade friction minimization | Upgrade link in every trial email goes directly to Razorpay checkout (pre-filled with email). One click to payment. No account creation required (already logged in). Offer: "Upgrade now and keep your account history." |
| Conversion analytics | `conversion_events` table: `user_id`, `event_type ENUM('trial_start','email_open','upgrade_click','upgrade_complete','trial_expire_no_upgrade')`, `event_at TIMESTAMPTZ`. Track conversion funnel: signup → email open → upgrade click → payment complete. Target: 8–12% trial-to-paid conversion (Indian fintech benchmark). |
| A/B test email subject lines | Listmonk A/B campaign: 50% "Your OptionPulse signals for [date]" vs. 50% "[3 signals fired today] See what Bank Nifty OI is telling you." Track open rate (target > 40%). Winner subject line used from day 3 onward. |
| Referral program | Trial users get a referral code. Share code → referred user gets 14-day trial instead of 7. Referrer gets 1 month free on their next paid period if referred user upgrades. `referral_code TEXT` in `subscriber_profiles`. |

---

#### Workstream 3 — Trial Analytics Dashboard (Founder-Facing)

| Task | Detail |
|---|---|
| Funnel metrics | Grafana panel (founder-only): Daily new trial signups, daily conversions (trial → paid), conversion rate % (7-day rolling), average days-to-convert, drop-off rate by day (day 1 vs. day 3 vs. day 7). |
| Signal engagement tracking | Which signals generate most email opens and upgrade clicks? Tracked via Listmonk click tracking on upgrade CTAs. Tag each upgrade click with the signal that was shown in that email. Identify highest-converting signal types. |
| Cohort analysis | Monthly cohort table: for trial users who started in month M, what % converted by M+1, M+2, M+3? Postgres query, refreshed weekly. |

---

#### TRIAL Exit Gate

```
[ ] Trial signup flow working end-to-end (signup → email verify → first digest within 24h)
[ ] 7-day onboarding email sequence sending correctly
[ ] Hard paywall enforced on day 8 (access blocked, verified in staging test)
[ ] Trial → Paid upgrade working via Razorpay from upgrade email link
[ ] Signal tease showing "X of Y signals" correctly
[ ] Conversion analytics capturing trial_start and upgrade_complete events
[ ] First 10 external trial signups onboarded
[ ] First organic trial → paid conversion (no incentives, real user)
[ ] Trial conversion rate > 5% after first 30 days
```

---

## Part 2 — Frontend

> Frontend starts ONLY after Part 1 backend is complete (all phases P0 through TRIAL exit gates
> passed). ADR-0011 is immutable. Do not scaffold, stub, or commit any frontend code before then.

---

### FE1 — Web Dashboard

**Objective:** Visual interface for paying subscribers. Real-time signal flow, option chain viewer,
portfolio context. Paid tier value amplified by visualization.

---

#### Workstream 1 — Framework & Architecture

| Task | Detail |
|---|---|
| Next.js setup | Next.js 14+ (App Router), TypeScript, Tailwind CSS. Self-hosted via Docker Compose (added service: `frontend`). Nginx reverse proxy: `/` → frontend, `/api/v1` → backend API, `/auth` → Authentik. No Vercel, no Netlify. |
| Authentication | next-auth v5 with Authentik OIDC provider. Session stored in encrypted cookie. JWT verified against Authentik JWKS endpoint. SSR pages use `getServerSession`. Client components use `useSession`. Redirect to `/login` if unauthenticated. |
| State management | React Query (TanStack Query) for server state (API fetches, caching, background refresh). Zustand for local UI state (filters, selected underlying, layout preferences). No Redux. |
| Real-time updates | SSE from `GET /v1/signals/stream` (backend SSE endpoint). React custom hook `useSignalStream()`. On new signal: insert into React Query cache, show toast notification (shadcn/ui). WebSocket alternative if SSE reliability proves insufficient. |
| Tier-aware UI | `useTier()` hook returns `{tier, isFounder, isPaid, isTrial}`. Locked features show padlock icon with upgrade prompt (not hidden — visible but locked). Upgrade modal: Razorpay embedded checkout iframe. |

---

#### Workstream 2 — Real-Time F&O Flow Visualization

| Task | Detail |
|---|---|
| Signal feed | Scrolling card list. Card: signal type badge (color-coded), symbol + strike + expiry, confidence meter (0–100), AI narrative (paid/founder) or teaser (trial), timestamp, enrichment chips (VIX, PCR, FII direction). New cards slide in from top. Animation: fade-in + yellow highlight for 3 seconds. Filter bar: by signal type, by underlying, by confidence. |
| Signal detail modal | Click card → full detail: all 18 enrichment fields displayed, full AI narrative, GEX context chart (Recharts line chart), option chain snapshot at signal time, historical context (last 5 times this signal fired for this instrument). Paid/founder only. |
| Signal heatmap | Heat map: x-axis = strikes (ATM ±15), y-axis = signal type. Cell color = signal count today. Shows at a glance which strikes are most active. Updated every 3 minutes. |
| Live ticker | Top bar scrolling ticker: Nifty spot, BankNifty spot, India VIX, top OI change pair. Updated every 30 seconds (NSE scrape data). |

---

#### Workstream 3 — Option Chain Viewer

| Task | Detail |
|---|---|
| Interactive option chain table | NIFTY and BANKNIFTY (switchable). Strikes: ATM ±20 (configurable). Columns: CE OI, CE ΔOIA, CE IV, CE LTP, Strike, PE LTP, PE IV, PE ΔOI, PE OI. Sort by strike. Color: high OI concentration = darker green. CE side = blue tint, PE side = red tint. |
| OI change highlighting | Cells with |ΔOIA| > 10,000 contracts highlighted. Positive ΔOIA (adding) = green border. Negative (draining) = red border. Threshold configurable in user preferences. |
| PCR bar | Above option chain: PCR current value + 5-day chart (sparkline). Color: PCR < 0.7 = bright green, 0.7–1.3 = neutral, > 1.3 = bright red. |
| Max pain overlay | Vertical line at max pain strike. Label: "Max Pain: 24,000 | Spot: 24,156 | Divergence: +156". Divergence color: within ±100 = neutral, > 100 = orange, > 200 = red. |
| GEX visualization | Below option chain: per-strike GEX bar chart (Recharts). Positive bars (dealer long gamma = suppressed vol) = green. Negative bars = red. Net GEX total and percentile shown. |
| Data freshness | Last updated timestamp shown. Paid: refreshes every 3 minutes during market hours. Trial: refreshes every 30 minutes (degraded). Countdown timer to next refresh shown. |

---

#### Workstream 4 — India VIX, FII/DII, PCR Widgets

| Task | Detail |
|---|---|
| India VIX gauge | Recharts RadialBarChart. Current VIX value center. Arc segments: 0–15 (green), 15–20 (yellow), 20–25 (orange), 25–30 (red), 30+ (dark red). 52-week percentile shown. 30-day sparkline. Last 5 VIX threshold crossings listed. |
| FII/DII flow chart | Daily bar chart (Recharts BarChart): FII net equity (blue bars), DII net equity (orange bars). X-axis: last 20 trading days. Running monthly total line overlay. FII F&O net as separate line (dotted). |
| PCR time series | Line chart: PCR for NIFTY + BANKNIFTY. X-axis: intraday (9:15–15:30 in 3-min intervals) or past 10 days. Threshold bands: 0.5 (red) and 1.5 (red) dashed horizontal lines. |
| Bulk/block deals widget | Compact table: today's deals. Symbol, type (bulk/block), value (Cr), client type (institutional/retail based on name pattern). Click to expand: full detail + 30-day history for that symbol. |

---

#### Workstream 5 — Dashboard Gating

| Task | Detail |
|---|---|
| Feature matrix | Founder: everything, real-time. Paid: signal feed (15-min delayed), option chain (3-min refresh), VIX/FII/PCR widgets, signal detail modal, bulk/block deals, 30-day history. Trial: signal feed (EOD only, top 3, no modal), option chain (30-min refresh, no GEX), VIX widget (current only), bulk/block (today only). |
| Upgrade prompts | Locked features show overlay: feature screenshot + "Upgrade to PAID — ₹499/month" button. Non-intrusive: appears on hover for paid-locked features, persists for trial-locked features. One-click Razorpay checkout. |
| Mobile responsive | Tailwind responsive classes. Mobile: single-column layout, bottom tab bar (Signals, Options, FII/DII, Deals). Desktop: multi-pane layout. Target: usable on iPhone 12+ and Android mid-range. |

---

#### FE1 Exit Gate

```
[ ] Dashboard live, accessible to subscribers at production domain
[ ] Signal feed updating in real-time for paid/founder during market hours
[ ] Option chain viewer showing correct data, PCR bar and max pain overlay working
[ ] FII/DII chart, VIX gauge, bulk/block table all rendering correctly
[ ] Trial users see locked overlays on premium features with upgrade prompts
[ ] Razorpay checkout embedded and working from upgrade modal
[ ] Auth working: Authentik OIDC login, session persists, logout clears session
[ ] Mobile responsive layout working on iPhone Safari and Android Chrome
```

---

### FE2 — PDF Report Generation

**Objective:** Automated daily PDF reports for paid subscribers. Custom on-demand reports for
future premium tier. Professional-quality output with SEBI disclaimer on every page.

---

#### Workstream 1 — Report Engine

| Task | Detail |
|---|---|
| WeasyPrint generation | Python `services/reports/` FastAPI service. `weasyprint` library: renders HTML + CSS to PDF server-side. No Chromium dependency. HTML templates in Jinja2. Fonts: Inter (Google Fonts, self-hosted). Charts: Matplotlib generates PNG, embedded base64 in HTML. |
| Report types | (A) Daily EOD Report — auto-generated at 8:00 PM IST. (B) Weekly Report — auto-generated Monday 7:00 AM IST for prior week. (C) Expiry Day Report — generated at 4:00 PM IST on Thursday (post-expiry analysis). (D) Custom Report — on-demand, user specifies date range + underlying + signal types (pro future feature). |
| MinIO storage | PDF stored in MinIO bucket `reports/{year}/{month}/{user_id}/report_{date}_{type}.pdf`. Presigned URL (expires 7 days) sent via email. Founder's reports stored indefinitely. Paid subscriber reports stored 90 days. |

---

#### Workstream 2 — Report Content

| Page | Content |
|---|---|
| Cover | Date, market summary (Nifty close, BankNifty close, India VIX, PCR), today's expiry status, total signals fired (by tier). OptionPulse logo. |
| Option Chain Analysis (p2) | Top 10 OI changes (call side), top 10 OI changes (put side). GEX chart for NIFTY + BANKNIFTY. Max pain chart. |
| Signal Summary (p3) | All signals fired today, grouped by signal type. Table: time, symbol, strike, confidence, 1-line narrative. |
| Sweep & Block Activity (p4) | Intraday sweeps and block trades. Timeline chart (time × notional value). |
| Bulk & Block Deals (p5) | Full deals table. Summary: total value, top 5 by value, institutional vs. retail breakdown. |
| FII/DII Flow (p6) | Daily bar chart (equity + F&O). Running monthly total. Contextual analysis (1 paragraph, SEBI-safe). |
| Insider Activity (p7) | BSE disclosures from past 7 days. Table: insider name, company, transaction, quantity, value. |
| Macro Context (p8) | India VIX vs. 52-week history chart. USD/INR, crude, gold spot prices. POSOCO power data if anomalous. |
| Calendar (p9) | Upcoming: expiry dates (next 4 weeks), earnings dates, NSE holidays, RBI MPC dates. |
| Disclaimer (every page footer) | Full SEBI disclaimer text. "OptionPulse is not a SEBI-registered Research Analyst or Investment Adviser." |

---

#### FE2 Exit Gate

```
[ ] Daily PDF report auto-generated and downloadable at 8:00 PM IST
[ ] Weekly report generated every Monday for prior week
[ ] Expiry day report generated every Thursday post-market
[ ] SEBI disclaimer present on every page footer
[ ] All charts rendering correctly in PDF (no broken images)
[ ] MinIO storage working, presigned URLs included in email
[ ] PDF linked in daily digest email for paid subscribers
```

---

### FE3 — Alert Management UI

**Objective:** Self-service filter configuration, alert history, subscription management. Reduces
founder support burden. Users manage their own preferences without intervention.

---

#### Workstream 1 — Filter Preferences UI

| Task | Detail |
|---|---|
| Filter builder | Form: (1) Instruments: multi-select from NSE instrument list (autocomplete), or toggle "All instruments". (2) Signal types: checkbox grid (all 25 types shown, 12 enabled by default). (3) Minimum confidence: slider 0–100. (4) Minimum notional: input (in lakhs). (5) Option types: CE / PE / FUT toggles. (6) Expiry types: weekly / monthly toggles. (7) PCR thresholds: range slider. Save button. |
| Filter preview | After any change: "Based on this filter, X signals would have fired in the last 7 days" — live preview from `POST /v1/filters/preview`. Shows signal list below form. Updates on filter change (debounced 500ms). Lets user tune before saving. |
| Saved presets | Dropdown: select from founder-created presets (NIFTY_FOCUSED, HIGH_VALUE_ONLY, EXPIRY_PLAYS). Load into form. User can modify and save as custom. |
| Filter change history | Accordion: last 5 filter saves with timestamp. "Restore" button to revert. |

---

#### Workstream 2 — Alert History

| Task | Detail |
|---|---|
| Alert history list | Paginated list (20/page). Columns: Time, Signal Type, Symbol, Strike, Confidence, Channels (email ✓/✗, telegram ✓/✗), Status (delivered/bounced/pending). Searchable by symbol, date range, signal type filter. |
| Alert detail | Click alert → modal: full signal detail (same as signal detail modal in FE1), delivery status per channel, AI narrative that was sent. |
| Alert acknowledgment | "Mark as Reviewed" button. Filters out from "unreviewed" list. Bulk acknowledge (mark all read). |
| Delivery status | Real delivery status from `delivery_log` table. Email: delivered (Listmonk webhook), Telegram: sent. Shows if bounce occurred (address invalid, spam filter). |

---

#### Workstream 3 — Subscription & Account Management

| Task | Detail |
|---|---|
| Subscription status | Current tier (trial/paid), days remaining on trial / next billing date, plan name, price. |
| Upgrade/downgrade | "Upgrade to PAID" → Razorpay checkout modal (embedded iframe). "Cancel subscription" → confirmation modal (are you sure? downgrade happens at period end). |
| Billing history | Table: date, amount, plan, status (paid/failed/refunded). Download invoice link (Razorpay invoice PDF). |
| Notification preferences | Toggle: email alerts on/off. Toggle: Telegram on/off. Alert hours: market hours only (9:15–15:30) or all hours. Deduplication window: 15min / 30min / 1h / once per day (per signal type). |
| Telegram linking | "Link Telegram" button → deep link to Telegram bot. Shows current linked account (or "not linked"). "Unlink" button. |
| API key management | Paid tier: "Generate API Key" button. Shows key hash (never raw after creation). Label input. Usage stats: requests today, this month, total. Rate limit display (100 req/min). Revoke key button. |
| Account security | Change email, change password (Authentik flows). Active sessions list. "Log out all devices" button. Delete account option (with 30-day data retention policy disclosure). |

---

#### FE3 Exit Gate

```
[ ] Filter builder saving and immediately applying to signal routing
[ ] Filter preview showing accurate historical signal count
[ ] Alert history showing all past alerts with delivery status
[ ] Subscription management: current status, upgrade CTA, cancel flow
[ ] Billing history showing Razorpay transactions
[ ] Telegram linking flow working end-to-end
[ ] API key generation and revoke working for paid users
[ ] Filter presets loadable and editable
```

---

### P5 — Scale & Break-Even

**Objective:** Cross break-even. Migrate to K3s for production resilience. Build growth engine.
Target: 200+ paid subscribers at ₹499/month. Monthly revenue: ₹1,00,000+.

---

#### Workstream 1 — K3s Migration

| Task | Detail |
|---|---|
| K3s cluster setup | 3-node K3s cluster (can run on 3 VMs or bare-metal servers). 1 control plane + 2 worker nodes. PVC for ClickHouse data (local-path or NFS). HPA on: Rust classifier (scale 1→5 replicas based on Redpanda lag), delivery service (scale 1→3 based on queue depth), frontend (scale 1→3 based on CPU). |
| Classifier partition scaling | NIFTY events → partition 0–1 (2 classifier replicas). BANKNIFTY events → partition 2–3. STOCK events → partition 4–7 (4 replicas — more instruments). Redpanda partition-based routing. Each replica handles only its partition. |
| ClickHouse read replica | Add ClickHouse replica node. Primary: all writes. Replica: dashboard queries and API historical queries. Replication lag target: < 1 second. |
| Ingress + TLS | K3s Traefik ingress. Let's Encrypt TLS via cert-manager. Domains: `app.optionpulse.in` (FE), `api.optionpulse.in` (API), `admin.optionpulse.in` (founder tools). |
| Migration trigger | Trigger at 300+ subscribers OR any of: single-host memory > 80% sustained, Redpanda consumer lag > 10,000 messages on peak days, ClickHouse query p95 latency > 5s. |

---

#### Workstream 2 — Break-Even Engine

| Task | Detail |
|---|---|
| Unit economics | Fixed monthly infra cost target: < ₹15,000 (self-hosted stack, 3 VMs). Variable cost per subscriber: ~₹0 (no per-subscriber vendor cost). Break-even: 30 paid subscribers at ₹499 = ₹14,970 (covers infra). Comfortable margin begins at 100 subscribers (₹49,900/month). Target ₹1,00,000/month = 200 subscribers at ₹499 or mix of ₹499 + ₹999 plans. |
| Growth channels | (1) r/IndianStreetBets: regular valuable posts (descriptive option data analysis), link in profile. (2) Twitter/X Indian FinTwit: daily signal teaser posts ("BankNifty 50,000 CE saw 3L OI added in 15 minutes today"). (3) YouTube: weekly video "what the options data showed this week" (descriptive, not advisory). (4) SEO: target "NSE F&O OI analysis", "Bank Nifty OI spike", "India VIX tracker", "PCR analysis India". (5) NSE discussion forums + Telegram groups (non-spam, genuine value). (6) Word-of-mouth: referral program from TRIAL phase. |
| HNI / prop desk tier | New tier: ₹4,999/month. Includes: white-glove filter setup, dedicated Telegram group, PDF reports, API access (1000 req/min). Target: 10 HNI users = ₹49,990/month additional. Sales: direct outreach to prop desk operators, trading room managers. |
| Churn reduction | Target: < 8% monthly churn. Tactics: (1) Weekly insight email (descriptive market analysis, reminds them of product value). (2) Monthly "what we improved" changelog email. (3) Alert quality improvements (quarterly confidence model recalibration). (4) Dedicated support Telegram group for paid users (founder answers questions). |
| Revenue dashboard | Grafana panel: MRR (monthly recurring revenue), subscriber count by tier, churn rate, new subscriber rate, trial-to-paid conversion rate, average revenue per user. Daily email to founder at 8 AM with key metrics. |

---

#### Workstream 3 — CDN + Performance

| Task | Detail |
|---|---|
| Static asset CDN | Nginx/Caddy with aggressive caching for: Next.js static assets (JS/CSS bundles, fonts), MinIO presigned PDF downloads (served via CDN URL), dashboard chart images. Cache-Control: `max-age=31536000, immutable` for hashed assets. |
| API response caching | Redis cache for: `/v1/vix` (30-second TTL), `/v1/pcr` (30-second TTL), `/v1/oi-summary/{date}` (permanent after market close), `/v1/bulk-block/{date}` (permanent after 5 PM). Saves ClickHouse query load during peak dashboard usage. |
| Thursday expiry load test | Bank Nifty expiry Thursdays: highest-traffic event. Load test: 500 concurrent subscribers checking dashboard + 200 concurrent API requests. Target: all dashboards responsive < 2s under this load. Profile before K3s migration, resolve bottlenecks. |
| ClickHouse query optimization | Add materialized columns for frequent filter patterns. Tune `max_threads` for dashboard queries. Separate query quota for API (100 queries/min) vs. internal classifier (unlimited). |

---

#### P5 Exit Gate

```
[ ] Break-even crossed: ≥ 30 paid subscribers (infra covered), target 200+ for ₹1L/month MRR
[ ] K3s migration complete with all services running on cluster
[ ] HPA tested: classifier auto-scales on Redpanda lag, frontend auto-scales on CPU
[ ] Thursday expiry load test passed: p95 dashboard response < 2s under 500 concurrent users
[ ] Monthly churn < 8% for 3 consecutive months
[ ] Revenue dashboard showing MRR, churn, conversion rate in Grafana
[ ] HNI tier launched with at least 2 paying HNI/prop desk subscribers
[ ] CDN serving static assets, API cache hitting > 80% for hot endpoints
```

---

## Phase Gates Summary

### Part 1 — Backend

| Phase | Key Deliverable | Exit Criteria Summary |
|---|---|:---|
| **P0 — Foundation & Jugaad Stack** | 7 broker adapters (+ Shoonya/Alice Blue), NSE/BSE scrapers, MCX feed, Bhavcopy ingest, GEX engine, schema | Bhavcopy ingest green 5 days; Kite adapter stable; all 6 fallback stubs present; 5-day founder digest validated |
| **P1 — Ingestion & 25 Classifiers** | Rust classifier, all 25 signals, alternative data | All 25 signals unit-tested; 5 signal types fire in live 5-day test; Rust 1000 ticks/s |
| **P2 — Enrichment & AI** | 10+ enrichment fields, Qwen2.5 narrative, advice filter 30+ tests | 100% adversarial tests blocked; pre-market brief delivered 3 days; enrichment complete |
| **P3 — Delivery, Billing & Routing** | 3-tier delivery, Razorpay, Authentik, API keys | Founder god-mode delivery working; Razorpay lifecycle complete; staging end-to-end pass |
| **FOUNDER — Personal Command Center** | CLI dashboard, backtest engine, morning brief | Dashboard running; backtest replaying 1 year; brief arriving 7:30 AM for 5 days |
| **PAID — Public Paid Tier Launch** | Paid pipeline, custom filters, beta launch | 10 beta users invited; p95 alert latency < 5s; first real paid subscriber |
| **TRIAL — Free Trial Launch** | 7-day trial funnel, conversion engine | First 10 external signups; first organic trial→paid conversion; conversion rate > 5% |

### Part 2 — Frontend

| Phase | Key Deliverable | Exit Criteria Summary |
|---|---|:---|
| **FE1 — Web Dashboard** | Real-time signal feed, option chain, VIX/FII widgets | Live, real-time for paid, mobile-responsive, auth working |
| **FE2 — PDF Reports** | Daily/weekly auto PDF, WeasyPrint, MinIO | Daily PDF generated 8 PM IST, SEBI disclaimer on every page |
| **FE3 — Alert Management** | Filter builder, alert history, subscription self-service | Filter saves work; alert history accurate; Razorpay upgrade/cancel working |
| **P5 — Scale & Break-Even** | K3s, HPA, break-even, HNI tier | ≥30 paid (infra covered); K3s live; Thursday load test passed; churn < 8% |

---

## Signal Availability Matrix

| Signal Type | Available From | Tier Access |
|---|---|---|
| OI_SPIKE | P1 | Founder + Paid + Trial (tease) |
| OI_VELOCITY | P1 | Founder + Paid |
| OI_DRAIN | P1 | Founder + Paid |
| PCR_EXTREME | P1 | Founder + Paid + Trial (tease) |
| PCR_TREND | P1 | Founder + Paid |
| SWEEP | P1 | Founder + Paid |
| BLOCK_DEAL (F&O) | P1 | Founder + Paid |
| BULK_DEAL (equity) | P1 | Founder + Paid + Trial (tease) |
| GEX_FLIP | P1 | Founder + Paid |
| GEX_EXTREME | P1 | Founder + Paid |
| MAX_PAIN_DIVERGENCE | P1 | Founder + Paid |
| INDIA_VIX_SPIKE | P1 | Founder + Paid + Trial (tease) |
| INDIA_VIX_THRESHOLD | P1 | Founder + Paid + Trial (tease) |
| IV_PERCENTILE_EXTREME | P1 + P2 (enrichment) | Founder + Paid |
| PUT_WRITING | P1 | Founder + Paid |
| CALL_WRITING | P1 | Founder + Paid |
| SHORT_COVER | P1 | Founder + Paid |
| LONG_UNWIND | P1 | Founder + Paid |
| FII_CAPITULATION | P1 | Founder + Paid + Trial (tease) |
| FII_ACCUMULATION | P1 | Founder + Paid |
| INSIDER_BUY | P1 | Founder + Paid |
| DELIVERY_SPIKE | P1 | Founder + Paid |
| SECTOR_ROTATION | P1 | Founder + Paid |
| EXPIRY_SETUP | P1 + P2 (pre-market) | Founder + Paid |
| YOUTUBE_SENTIMENT | P2 | Founder + Paid |
| Pre-Market Daily Brief | FOUNDER phase | Founder only |
| Backtest Engine | FOUNDER phase | Founder only |
| CLI Terminal Dashboard | FOUNDER phase | Founder only |
| Custom Filters | P3 | Paid + Founder |
| API Access | P3 | Paid + Founder |
| PDF Reports | FE2 | Paid + Founder |
| Web Dashboard | FE1 | All tiers (gated) |

---

> Track gates, not dates. Every gate has measurable exit criteria — no guesswork, no "it feels
> done." The product must be useful to the founder personally before a single external user is
> invited. Backend is complete before frontend begins. Revenue starts after PAID exit gate.
> Break-even is survivable, crores is the destination.

---

*OptionPulse Roadmap v0.2.0 — God-Tier Plan. ITER-002. Founder-first. Gates over dates.*
