# ARCHITECTURE — System Design (What & Why)

> Owns system design. Links ADRs (INV-3).

## Overview

Event-driven pipeline, partitioned by symbol: Ingestion → Classifier → Enrichment → Delivery,
on a durable stream, with ClickHouse (flow) + Postgres (state) + Valkey (hot) + MinIO (cold).

Indian market context: NSE F&O is the primary universe (Nifty 50, Bank Nifty, Nifty Fin Service,
Nifty Midcap Select, stock F&O). Two permanent data layers: real-time via multi-broker API
(Kite primary + Upstox/Dhan/Fyers/Angel One failover), EOD via NSE Bhavcopy CSV (public domain).
Three delivery tiers: FOUNDER TIER (Tier 0 — you, real-time, all signals), PAID TIER (Tier 1 —
public subscribers, near-real-time, core signals), FREE TRIAL (Tier 2 — 7-day acquisition funnel,
EOD only). No OPRA. No paid vendor license. SEBI governs; data is descriptive only (ADR-0002).

```text
┌─────────────────────────────────────────────────────────────────────┐
│  DATA SOURCES (JUGAAD STACK)                                        │
│                                                                     │
│  7 Broker APIs ─────────────────────────────────────────┐          │
│    Kite WebSocket (primary, 3 connections × 1000 instr) │          │
│    Upstox API v2 (failover #1, 200 instruments)         │          │
│    Dhan API (failover #2, 30-day token)                 ├─→ Multi-Provider │
│    Fyers API v3 (failover #3, 20-level DOM)             │     Registry     │
│    Angel One SmartAPI (failover #4, TOTP scriptable)    │          │
│    Shoonya/Finvasia (failover #5, MCX, zero brokerage)  │          │
│    Alice Blue ANT (failover #6, unlimited WS instruments)│          │
│                                                         │          │
│  NSE Hidden JSON APIs ──────────────────────────────────┤          │
│    option-chain-indices, fiidiiTradeReact,               │          │
│    liveanalysis-pcr, allIndices, marketStatus           │          │
│                                                         │          │
│  NSE Bhavcopy CSV (EOD, public domain) ─────────────────┤          │
│  NSE/BSE Bulk & Block Deals (public) ───────────────────┤          │
│  BSE Insider Disclosures (public XML) ──────────────────┤          │
│  NSE Corporate Announcements ───────────────────────────┤          │
│                                                         │          │
│  YouTube Intel (youtube-transcript-api) ────────────────┤          │
│    ET Now · Zee Business · CNBC-TV18 · Bloomberg Quint  │          │
│                                                         │          │
│  Telegram Intel (Telethon, public channels only) ───────┤          │
│                                                         │          │
│  Reddit Sentiment (PRAW) ───────────────────────────────┤          │
│    r/IndianStreetBets · r/DalalStreetTalks              │          │
│                                                         │          │
│  Alternative Data ──────────────────────────────────────┘          │
│    POSOCO · IMD · NPCI · gem.gov.in · MarineTraffic                │
└─────────────────────────────────────────────────────────────────────┘
                               │
                               ▼
              ┌─────────────────────────────┐
              │  MultiProviderRegistry      │
              │  (failover chain, hot-swap) │
              └──────────────┬──────────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │  Redpanda       │
                    │  flow.raw       │
                    └────────┬────────┘
                             │
                             ▼
              ┌──────────────────────────────┐
              │  Classifier (Rust)           │
              │  25 signal types             │
              │  lot-size aware, EMA-scored  │
              └──────────────┬───────────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │  Redpanda       │
                    │  flow.events    │
                    └────────┬────────┘
                             │
              ┌──────────────┴───────────────┐
              │                              │
              ▼                              ▼
    ┌──────────────────┐          ┌──────────────────────┐
    │  ClickHouse sink │          │  Enrichment (Python) │
    │  (12 tables)     │          │  GEX · Max Pain ·    │
    └──────────────────┘          │  IV · VIX · FII/DII  │
                                  │  AI narrative        │
                                  └──────────┬───────────┘
                                             │
                                             ▼
                                    ┌─────────────────┐
                                    │  Redpanda       │
                                    │  flow.enriched  │
                                    └────────┬────────┘
                                             │
                              ┌──────────────┴───────────────┐
                              │  Delivery Router (3-tier)    │
                              │                              │
                  ┌───────────┼───────────────┐             │
                  ▼           ▼               ▼             │
           Tier 0          Tier 1          Tier 2           │
          FOUNDER          PAID          FREE TRIAL         │
        WhatsApp +      Email +         Email only          │
         Personal       Public          (EOD only,          │
        Telegram +      Telegram        7-day limit)        │
         Desktop        channel                             │
         (all 25        (filtered,                          │
        signals,        15-min delay,                       │
        real-time)      confidence>60)                      │
              └──────────────┴───────────────┘             │

Postgres holds users/subscriptions/attestations/audit (never on the hot path).
```

## Key Decisions

- Indian market pivot, no OPRA license needed — see ADR-0008.
- Descriptive-only AI narratives — see ADR-0002.
- Append-only compliance + status gating — see ADR-0003.
- Self-hosted zero-cap stack — see ADR-0004.
- Indian two-layer data strategy (live broker API + EOD Bhavcopy) — see ADR-0009.
- Indian data abstraction layer (multi-broker + NSE direct) — see ADR-0010.
- flow.events ClickHouse schema + Redpanda topic contract (Indian F&O fields) — see ADR-0007.
- Frontend-last strategy (backend complete before any frontend work) — see ADR-0011.
- Free-first strategy (free tier is primary product, paid is enhancement) — see ADR-0012.
- Frontend stack: Next.js App Router SSR dashboard, Authentik BFF SSO, SSE real-time feed — see ADR-0025.
- Multi-broker manual-confirm execution hand-off (Tier-0 founder-only; never auto-submits) — see ADR-0034.
- Multi-provider AI narrative backend (switchable registry, one B-AI-1 chokepoint) — see ADR-0035.
- Backend observability: structlog JSON + Prometheus /metrics + OpenTelemetry tracing, OSS self-hosted — see ADR-0036.
- Internal-only self-tuning confidence calibration (win-rate calibrates thresholds, never surfaces) — see ADR-0037.
- P5.G production upgrade money-core-first execution order (refines P5 sub-ordering) — see ADR-0038.

---

## JUGAAD Data Architecture

The JUGAAD STACK replicates what commercial platforms spend ₹1–2L/month on, at near-zero cost.
See `docs/JUGAAD.md` for legal risk analysis and implementation notes for each source.

### MultiProviderRegistry

```text
services/ingestion/market_data/registry.py
│
├── Primary: KiteAdapter (DATA_VENDOR=kite)
│     WebSocket tick stream (LTP, bid, ask, OI, volume, greeks)
│     REST snapshots (option chain, instrument master)
│     Historical candles (60d intraday, 20yr EOD)
│     Failover trigger: connection drop, auth failure, rate limit
│     Live pipeline: KiteConsumerService (services/ingestion/kite_consumer.py)
│       drives 3 KiteTicker connections (indices → connection 0), dedups ticks
│       in a 100ms Valkey window, and fans out RawEvents to Redpanda flow.raw
│       keyed by instrument_token. A failover watchdog detects a silent
│       disconnect (no ticks for 30s) and promotes Upstox to the hot path,
│       marking Kite unhealthy in the registry (failovers_total / lag_ms metrics).
│
├── Failover #1: UpstoxAdapter (DATA_VENDOR=upstox)
│     Upstox API v2 WebSocket — 200 instruments per connection
│     Automatic promotion when Kite is unavailable
│
├── Failover #2: DhanAdapter (DATA_VENDOR=dhan)
│     Persistent token — no daily re-login required
│     Useful for unattended overnight sessions
│
├── Failover #3: FyersAdapter (DATA_VENDOR=fyers)
│     Secondary live feed; same normalization interface
│
├── Failover #4: AngelOneAdapter (DATA_VENDOR=angel)
│     SmartAPI; requires TOTP for session renewal
│
├── Failover #5: ShoonyaAdapter (DATA_VENDOR=shoonya)
│     Finvasia Shoonya API — zero brokerage F&O
│     500+ WebSocket instruments (no stated cap)
│     MCX segment supported (commodity F&O via same adapter)
│     Persistent session (30-day token, no daily re-login)
│
├── Failover #6: AliceBlueAdapter (DATA_VENDOR=alice)
│     Alice Blue ANT API — unlimited WebSocket instruments
│     Broadest instrument coverage in the failover chain
│     MCX segment supported
│
├── Always-on: MCXCommodityAdapter
│     Kite/Shoonya MCX segment for commodity F&O
│     Instruments: CRUDEOIL, GOLD, GOLDM, SILVER, NATURALGAS, COPPER
│     Correlation signals: commodity OI → equity sector context
│     Runs 9:00 AM - 11:55 PM IST (MCX extended hours)
│
├── Always-on: NSEHiddenAPIAdapter
│     Runs independently alongside any broker adapter
│     Rate-limited (1 req/3 min per endpoint, polite)
│     Provides: option chain, FII/DII, PCR, allIndices, VIX, market status
│
├── Always-on: BhavCopyAdapter (DATA_VENDOR=nse_free)
│     Downloads and parses daily F&O Bhavcopy after market close
│     Normalized to FlowEvent with is_eod=True flag
│
├── Always-on: BulkBlockAdapter
│     NSE + BSE Bulk/Block Deal CSV files (intraday + EOD)
│     No rate limit — static file downloads
│
├── Async: YouTubeIntelAdapter
│     youtube-transcript-api (MIT license)
│     Channels: ET Now, Zee Business, CNBC-TV18, Bloomberg Quint
│     Extracts: ticker mentions, analyst calls, price targets
│     Produces YOUTUBE_SENTIMENT events to flow.raw
│
├── Async: TelegramIntelAdapter
│     Telethon library, public channels only (legal)
│     Produces TELEGRAM_MENTION events to flow.raw
│     Requires: TELEGRAM_API_ID + TELEGRAM_API_HASH (free, my.telegram.org)
│
└── Async: RedditSentimentAdapter
      PRAW library, r/IndianStreetBets + r/DalalStreetTalks
      Produces REDDIT_MENTION context events
      Free tier: 100 requests/minute
```

### NSE Hidden JSON API Endpoints

All endpoints are at `https://www.nseindia.com/api/`. These are publicly accessible, used by
dozens of OSS projects (nsepython, nsetools, nsepy). No authentication required beyond a session
cookie obtained from an initial GET to `nseindia.com`.

| Endpoint | Path | Data | Rate |
|---|---|---|---|
| Option chain | `/option-chain-indices?symbol=NIFTY` | Full option chain OI/LTP/greeks | 1 req/3 min |
| FII/DII trade | `/fiidiiTradeReact` | Daily FII + DII net flows | 1 req/3 min |
| PCR data | `/liveanalysis-pcr-allcombined` | Put/call ratio by symbol | 1 req/3 min |
| All indices | `/allIndices` | India VIX + all index LTPs | 1 req/3 min |
| Market status | `/marketStatus` | Exchange open/close status | 1 req/10 min |
| Bhavcopy F&O | (static URL, post-close) | Full EOD F&O OI/price/volume | 1×/day |

**Required headers:**

```python
headers = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
    "Referer": "https://www.nseindia.com/",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}
# Session cookie obtained via:
# session = requests.Session()
# session.get("https://www.nseindia.com", headers=headers, timeout=10)
```

### NSEDataHub — Pull-Source Scheduler

`services/ingestion/nse_hub.py` is the single APScheduler orchestrator (`Asia/Kolkata`) that
schedules every *pull-based* NSE/BSE source on its correct cadence, so no source is missed or
double-polled. It complements the *push-based* live tick path (`KiteConsumerService` → `flow.raw`).

| Job id | Trigger (IST) | Action | Emits |
|---|---|---|---|
| `option_chain` | every 180s | `OptionChainScraper.poll_all_symbols` | OI_VELOCITY / PCR_EXTREME / MAX_PAIN_DIVERGENCE |
| `fii_dii` | `*/30` 09–15 mon–fri | `NSEHiddenAdapter.fii_dii` → `flow.fii_dii_daily` + Valkey `live:fii_net:today` | FII_CAPITULATION (< −3000 Cr) / FII_ACCUMULATION (> 2000 Cr & Nifty down) |
| `india_vix` | `*/15` 09–15 mon–fri | `NSEHiddenAdapter.india_vix` → Valkey `live:vix` (classifier input) | — |
| `premarket_setup` | 07:45 mon–fri | stub (filled in P2.2) | — |
| `bhavcopy_daily` | 18:30 mon–fri | `BhavcopyCPipeline.run_daily` | — |
| `bse_insider` | 17:00 mon–fri | `BSEScraper.get_insider_trades` | INSIDER_BUY (director/promoter/KMP buys) |
| `block_deals_preopen` | every min hour=8, window-gated 08:45–09:00 | block-deal poll | BLOCK_DEAL (> 5× avg daily notional) |
| `bulk_deals` | 17:30 mon–fri | NSE/BSE bulk-deal CSV | BULK_DEAL (> 0.5% of equity) |

All eight jobs emit only **derived FlowEvent signals** to `flow.events` (B-DATA-1); raw market data
never leaves the ingestion layer. `BSEScraper` parses insider-dealing HTML with the stdlib
`html.parser` (no BeautifulSoup dependency).

### Alternative Data Sources

| Source | Data | Proxy signal |
|---|---|---|
| POSOCO (power.gov.in) | Daily electricity generation by regional grid | Industrial activity → metals, cement, power stocks |
| IMD (imd.gov.in) | Monsoon rainfall data | Agriculture stocks, FMCG rural sentiment |
| MarineTraffic (free tier) | Ship movements at Indian ports | Adani Ports, JSW Steel, NMDC volumes |
| FlightRadar24 (free tier) | Indian domestic aviation traffic | IndiGo, SpiceJet load factor proxy |
| NPCI UPI stats (npci.org.in) | Monthly UPI transaction volumes | Fintech, payments sector sentiment |
| gem.gov.in | Government procurement tenders awarded | Infra, defence, IT services order flow |

### Free API Tier Multiplier

Where free tier has per-account call limits, multiple free accounts are used legally:

| Provider | Per account | 3 accounts | Usage |
|---|---|---|---|
| Alpha Vantage | 5 calls/min, 500/day | 15 calls/min, 1500/day | Earnings calendar, fundamentals |
| Twelve Data | 800/day | 2400/day | Historical option chains |
| Finnhub | 60 calls/min | 180 calls/min | Corporate events, insider data |

---

## Stream Topics (Redpanda)

| Topic | Producer | Consumer(s) | Retention | Format |
|---|---|---|---|---|
| `flow.raw` | Ingestion service (Python) | Classifier (Rust) | No limit | JSON `RawEvent` (proto-compatible shape) |
| `flow.events` | Classifier (Rust) | ClickHouse sink, Enrichment | 7 days | JSON `FlowEvent` (proto-compatible shape) |
| `flow.enriched` | Enrichment service (Python) | Delivery | 7 days | JSON `EnrichedEvent` |

Schema contract: `proto/flow.proto`. JSON used in lieu of generated protoc code until codegen
is wired in (see `services/ingestion/transform.py`). See ADR-0007 for engine/partition/ordering
rationale and Indian F&O field additions.

**`FlowEvent` contract enforcement (P5.H5).** Three hand-edited definitions must stay in
lock-step: `proto/flow.proto` (canonical wire contract), the Rust `FlowEvent` struct
(`services/classifier/src/models.rs` — proto fields + the producer-only `source` provenance tag,
ADR-0023), and the ClickHouse `flow.events` columns (`db/clickhouse/init.sql` + the 002 ALTER).
The `schema-contract` CI job (`ci/schema_contract_ci.py`, stdlib) fails the build on any field
drift; `event_id`→`id` and `timestamp_ms`→`ts` are documented renames, and `symbol` /
`notional_inr` / `tier_min` are the single audited not-persisted allow-list (transport-only —
PRB-018). A new field that lands on one side only breaks CI rather than silently diverging.

## CI trust model (P5.H5)

CI is Gitea-only (self-hosted act-runner, `.gitea/workflows/`). The invariant: a green board means
every test ran and every service linted — no silent skips. Coverage is enforced structurally, not by
convention:

- **Every `tests/*` dir runs.** Dedicated jobs cover signals, jugaad, onboarding, analytics,
  backtest, execution, observability, perf (formerly never executed) alongside the existing
  ingestion/db/delivery/billing/auth/reports/terminal jobs. Async suites run under
  `--asyncio-mode=auto` (+`pytest-asyncio`), not skipped — a deliberately-broken async test FAILS.
- **Every Python service is ruff-linted** by `lint-all-services` (E,F,I) over all `services/*`.
- **The assembled app boots** — `fastapi-smoke` starts `build_app()` over live Postgres + ClickHouse
  and probes `/healthz` + a tier-gated route (401 unauthenticated, B-CMP-3).
- **Cross-service + LLM gates** — `schema-contract` (FlowEvent drift) and `advice-ollama-gate`
  (the LLM narrative path filters directive output → template, B-AI-1/B-AI-2) run on every push.

---

## All 25 Signal Types

Classified by the Rust classifier from `flow.raw` events. Each signal maps to one of the 25 types;
`SINGLE` is the catch-all for unclassified events.

### OI & Positioning Signals

| # | Signal | Threshold / Formula | Source |
|---|---|---|---|
| 1 | **OI_SPIKE** | OI addition > 5× 5-day average OI addition for that strike | Bhavcopy / Kite OI feed |
| 2 | **OI_VELOCITY** | OI adding at > 1 lakh contracts/minute (urgent intraday) | Kite WebSocket (live only) |
| 3 | **OI_DRAIN** | OI falling at > 2× 5-day average drain rate (position unwinding) | Bhavcopy / Kite OI |
| 4 | **PCR_EXTREME** | Put/Call Ratio < 0.5 (extreme call skew) or > 1.5 (extreme put skew) | NSE hidden API / Kite |
| 5 | **PCR_TREND** | PCR moves from neutral zone (0.6–1.2) to extreme in < 30 minutes | NSE hidden API |

### Order Flow Signals

| # | Signal | Threshold / Formula | Source |
|---|---|---|---|
| 6 | **SWEEP** | ≥ 3 rapid fills across different strikes/expiries of same underlying within 60 seconds | Kite WebSocket |
| 7 | **BLOCK_DEAL** | Trade in block deal window (8:45–9:00 AM IST), notional ≥ ₹5 Cr or lot-normalized score ≥ 5× EMA | NSE/BSE Bulk-Block CSV |
| 8 | **BULK_DEAL** | Single transaction > 0.5% of total shares of a listed company | NSE/BSE Bulk-Block CSV |

### GEX (Gamma Exposure) Signals

| # | Signal | Threshold / Formula | Source |
|---|---|---|---|
| 9 | **GEX_FLIP** | Net GEX crosses zero (dealer gamma regime change) | Computed from option chain |
| 10 | **GEX_EXTREME** | Net GEX at 52-week high (positive) or low (negative) | Computed from option chain |

### Max Pain Signal

| # | Signal | Threshold / Formula | Source |
|---|---|---|---|
| 11 | **MAX_PAIN_DIVERGENCE** | Spot price > 200 points from max pain strike for Nifty/BankNifty | Computed from option chain |

### Volatility Signals

| # | Signal | Threshold / Formula | Source |
|---|---|---|---|
| 12 | **INDIA_VIX_SPIKE** | India VIX rises > 10% in 15 minutes | NSE allIndices API |
| 13 | **INDIA_VIX_THRESHOLD** | India VIX crosses 15, 20, or 25 (regime threshold crossings) | NSE allIndices API |
| 14 | **IV_PERCENTILE_EXTREME** | IV rank > 80% or < 20% for index options (vs 30-day IV history) | Kite greeks / computed |

### Options Writing / Unwinding Signals

| # | Signal | Threshold / Formula | Source |
|---|---|---|---|
| 15 | **PUT_WRITING** | PE OI adding AND PE premium rising simultaneously (support being written) | Kite WebSocket + option chain |
| 16 | **CALL_WRITING** | CE OI adding AND CE premium rising simultaneously (resistance being sold) | Kite WebSocket + option chain |
| 17 | **SHORT_COVER** | OI falling AND price rising (short sellers buying back) | Kite WebSocket + OI |
| 18 | **LONG_UNWIND** | OI falling AND price falling (longs exiting) | Kite WebSocket + OI |

### Institutional Flow Signals

| # | Signal | Threshold / Formula | Source |
|---|---|---|---|
| 19 | **FII_CAPITULATION** | FII net sell > ₹3,000 Cr in a single trading day | NSE FII/DII API / SEBI FPI stats |
| 20 | **FII_ACCUMULATION** | FII net buy > ₹2,000 Cr on a day when index is down | NSE FII/DII API / SEBI FPI stats |
| 21 | **INSIDER_BUY** | Director or promoter purchases company stock (from BSE insider disclosures) | BSE insider XML |
| 22 | **DELIVERY_SPIKE** | Delivery % > 2× 30-day average for the equity leg (institutional accumulation) | Bhavcopy delivery data |
| 23 | **SECTOR_ROTATION** | FII simultaneously net-selling one NSE sector while net-buying another | NSE FII/DII + sector mapping |

### Expiry & Intelligence Signals

| # | Signal | Threshold / Formula | Source |
|---|---|---|---|
| 24 | **EXPIRY_SETUP** | Unusual OI or PCR extreme in 24 hours before Thursday expiry (BankNifty Wed night / Nifty Thu) | Kite + option chain |
| 25 | **YOUTUBE_SENTIMENT** | ET Now / Zee Business / CNBC-TV18 transcript contains NSE symbol + analyst call + catalyst | YouTube transcript API |

---

## GEX Calculator

Gamma Exposure (GEX) measures the net dealer gamma position. When dealers are net long gamma
(positive GEX), they suppress volatility by selling into rallies and buying dips. When net short
gamma (negative GEX), they amplify moves. The GEX flip from positive to negative is a regime
change signal.

**Formula:**

```
GEX_per_strike = gamma_i × OI_i × lot_size_i × (spot²/100)

  where:
    gamma_i   = option gamma at strike i (from Kite greeks or Black-Scholes)
    OI_i      = open interest in contracts at strike i
    lot_size_i = NSE lot size for the underlying (e.g., 75 for Nifty, 30 for BankNifty)
    spot       = current index level

Net GEX = Σ(GEX_CE_i) - Σ(GEX_PE_i)   for all strikes i in the option chain

  Call options: dealers sold calls → dealers are short gamma → subtract
  Put options:  dealers sold puts → dealers are long gamma → add
  
  Convention: positive net GEX = dealer long gamma (vol suppression)
              negative net GEX = dealer short gamma (vol amplification)
```

**Implementation:**

- Computed every 3 minutes from each full NSE option chain snapshot
- Stored in `flow.gex_snapshots` ClickHouse table
- `GEX_FLIP`: previous snapshot net GEX sign ≠ current snapshot net GEX sign
- `GEX_EXTREME`: current |net GEX| >= 90th percentile of rolling 52-week GEX history
- Requires option greeks; for free tier (no Kite), Black-Scholes greeks are computed
  in-process from the NSE option chain prices (spot, strike, TTM, estimated IV)

---

## ClickHouse Tables (flow schema)

All tables use `MergeTree` engine on single-node; deferred to `ReplicatedMergeTree` at P5/K3s scale.
Canonical DDL: `db/clickhouse/init.sql` (base tables) + `db/clickhouse/migrations/002_indian_fo_schema.sql` (P0.3 — all India F&O tables). Rollback: `002_indian_fo_schema_down.sql`.

| Table | Engine | Ordered By | TTL | Purpose |
|---|---|---|---|---|
| `flow.events` | MergeTree | `(underlying_index, ts)` | 3 years | All classified signal events, 25 types |
| `flow.daily_summary` | SummingMergeTree (MV) | `(underlying_index, date, signal_type)` | 3 years | Per-ticker daily aggregates (fast query) |
| `flow.bhavcopy_daily` | MergeTree | `(symbol, date)` | 5 years | NSE Bhavcopy EOD: OHLCV, OI, delivery % |
| `flow.oi_snapshots` | MergeTree | `(underlying_index, strike, expiry, ts)` | 90 days | Live OI every 3 min from NSE option chain |
| `flow.gex_snapshots` | MergeTree | `(underlying_index, ts)` | 1 year | GEX per strike + net GEX, every 3 min |
| `flow.max_pain_history` | MergeTree | `(underlying_index, expiry, ts)` | 1 year | Max pain strike computed per option chain snapshot |
| `flow.fii_dii_daily` | MergeTree | `(date, segment)` | 5 years | FII + DII net equity + derivative flows |
| `flow.alternative_data` | MergeTree | `(source, ts)` | 2 years | POSOCO, IMD, NPCI, gem.gov.in ingested rows |
| `flow.youtube_mentions` | MergeTree | `(symbol, ts)` | 1 year | YouTube transcript intelligence events |
| `flow.telegram_mentions` | MergeTree | `(channel, symbol, ts)` | 90 days | Telegram public channel mention events |
| `flow.pcr_history` | MergeTree | `(underlying_index, ts)` | 1 year | PCR time series for trend detection |
| `flow.iv_history` | MergeTree | `(underlying_index, expiry, ts)` | 1 year | ATM IV for IV percentile computation |
| `flow.paper_trade_book` | MergeTree (append-only) | `(signal_type, ts)` | 3 years | Paper-trade simulation fills from `PaperBook` — hypothetical fill price, running P&L, no real orders (P5.G1) |
| `flow.order_intent_log` | MergeTree (append-only) | `(broker, ts)` | 3 years | `OrderIntent` records from multi-broker manual-confirm hand-off — audit trail; never contains auto-submitted orders; founder-only (P5.G2, ADR-0034) |
| `flow.confidence_calibration_history` | MergeTree (append-only) | `(signal_type, ts)` | 3 years | Win-rate calibration records from `Calibrator` — thresholds applied, accuracy metrics; **never surfaced externally** (P5.G5, ADR-0037) |

### flow.events Indian F&O Fields

| Field | Type | Description |
|---|---|---|
| `signal_type` | LowCardinality(String) | One of the 25 signal type names (e.g. `OI_SPIKE`) |
| `underlying_index` | LowCardinality(String) | `NIFTY`, `BANKNIFTY`, `FINNIFTY`, `MIDCPNIFTY`, or stock symbol |
| `lot_size` | UInt32 | NSE lot size for the contract |
| `expiry_series` | LowCardinality(String) | `weekly` or `monthly` |
| `expiry_date` | Date | Contract expiry date |
| `strike` | Float64 | Strike price in INR |
| `option_type` | LowCardinality(String) | `CE` (call) or `PE` (put) |
| `is_index` | Bool | True for index options, False for stock F&O |
| `oi_change` | Float64 | OI change vs prior session |
| `oi_5d_avg` | Float64 | 5-day average OI addition (denominator for OI_SPIKE) |
| `pcr` | Float64 | Put/call ratio for underlying at event time |
| `delivery_pct` | Float64 | Delivery % from Bhavcopy (equity leg) |
| `gex_net` | Float64 | Net GEX at time of signal (0 if not applicable) |
| `max_pain_strike` | Float64 | Max pain strike at time of signal |
| `india_vix` | Float64 | India VIX reading at time of signal |
| `confidence` | Float32 | Classifier confidence 0.0–1.0 |
| `tier_mask` | UInt8 | Bitmask: bit 0 = FOUNDER, bit 1 = PAID, bit 2 = TRIAL |
| `narrative` | String | Descriptive AI narrative (filled by enrichment; never directive) |
| `is_eod` | Bool | True if sourced from Bhavcopy (not real-time) |

---

## Classifier Service (`services/classifier/`)

Rust binary (`op-classifier-india`, P1.3). Consumes `flow.raw`, runs all **25** Indian F&O signal
checks against each tick, and publishes every fired `FlowEvent` to the `flow.events` topic (keyed by
symbol). Pure-Rust deps only — `rskafka` (Kafka), `reqwest`+`rustls` (ClickHouse HTTP), `redis`
(Valkey) — no C/cmake. The classifier does **not** write ClickHouse directly; the `flow.events`
topic is drained by the dedicated ClickHouse sink.

**Pipeline (`main.rs`):** deserialise `RawTick` → fold into per-instrument rolling state
(`InstrumentState`) to derive `oi_change` / `price_change_pct` → load market context
(`ContextProvider`) → run the 25-check dispatch table (`IndianFOClassifier::classify`) → publish each
fired event. Each `FlowEvent` is byte-for-byte the `nse_hub._emit` JSON shape, so the Rust classifier
and the Python NSE hub produce an identical downstream schema.

**Signal contracts** — every check is a pure `(&SignalSnapshot, &SignalContext, &Thresholds) ->
Option<FlowEvent>` (no I/O), so all 25 are unit-tested at their thresholds:

- **OI_SPIKE / OI_DRAIN / OI_VELOCITY**: OI-delta vs the strike's 5-day average (ClickHouse) and per-segment lots/min rate.
- **PCR_EXTREME / PCR_TREND**: live PCR (Valkey `live:pcr:{underlying}`) vs band; 30-min move.
- **SWEEP**: ≥ `min_strikes`/`min_fills` consecutive fills across strikes of one underlying.
- **BLOCK_DEAL / BULK_DEAL**: notional vs daily-avg multiple; single-trade share fraction.
- **GEX_FLIP / GEX_EXTREME**: sign change vs prior GEX; 52-week percentile — GEX is precomputed by the Python GEX engine and read from context.
- **MAX_PAIN_DIVERGENCE**: spot vs max pain (precomputed), Nifty 200pt / BankNifty 300pt / stock 1.5%.
- **INDIA_VIX_SPIKE / INDIA_VIX_THRESHOLD**: 15-min VIX delta; upward crossing of 15/20/25/30 (Valkey `live:vix`).
- **IV_PERCENTILE_EXTREME**: IV rank ≥80 or ≤20.
- **PUT_WRITING / CALL_WRITING**: CE/PE OI adding + premium rising (per-tick delta).
- **SHORT_COVER / LONG_UNWIND**: OI falling + price rising / falling (per-tick delta).
- **FII_CAPITULATION / FII_ACCUMULATION**: FII net daily flow vs threshold (₹3000 Cr / ₹2000 Cr on a down day).
- **INSIDER_BUY**: insider purchase flag from the BSE disclosure feed.
- **DELIVERY_SPIKE**: delivery % vs 30-day average.
- **SECTOR_ROTATION**: FII rotation flag.
- **EXPIRY_SETUP**: index within `setup_days_to_expiry` of Thursday expiry.
- **YOUTUBE_SENTIMENT**: ≥ `min_youtube_mentions` analyst mentions.

A tick may fire several signals at once; cross-source de-duplication (the NSE hub and option-chain
scraper also emit some of these from EOD / 3-min sources) is the delivery layer's job (P3).

**Per-instrument state (`InstrumentState`):** a `token -> (last OI, last price)` map; the first tick
for a token reports zero change, subsequent ticks report deltas. This is what makes OI/positioning
signals (defined on *change*) computable from a `flow.raw` tick that only carries the current values.

**Thresholds (`config/thresholds.toml`):** every numeric cutoff externalised; `Thresholds::load()`
overlays the file onto in-code defaults and falls back to defaults on a missing/malformed file.

**Confidence & tiering:** `apply_confidence_multipliers()` scales OI/positioning confidence by
VIX/FII/PCR/expiry context, clamped to `[0,100]`. Each event carries `tier_min` (0 = FOUNDER-only,
1 = PAID and above) consistent with the Python emitters' tier assignment.

**Narrative (B-AI-1 / B-AI-3):** the classifier writes a short, strictly descriptive `narrative`
built only from real classified fields — no prediction, no advice language, no fabricated numbers.
The richer AI narrative is added later in enrichment, behind the deterministic advice-filter.

---

## Enrichment Service (`services/enrichment/`)

Python asyncio service. Consumes `flow.events`, enriches each event, publishes `EnrichedEvent`
to `flow.enriched`.

**Enrichment pipeline:**

| Enricher | Source | Data added |
|---|---|---|
| OI enricher | Bhavcopy + Kite OI | `oi_change`, `oi_5d_avg`, open/close flag |
| GEX enricher | NSE option chain (every 3 min) | `gex_net`, `gex_per_strike`, flip/extreme detection |
| Max pain enricher | NSE option chain (every 3 min) | `max_pain_strike`, `max_pain_divergence_pts` |
| IV enricher | Kite greeks / Black-Scholes | `iv_percentile` vs 30-day IV history |
| PCR enricher | NSE hidden API | `pcr`, `pcr_signal`, `pcr_trend_15m` |
| VIX enricher | NSE allIndices API | `india_vix`, `vix_percentile`, `vix_delta_15m` |
| Corporate enricher | NSE announcements | Upcoming earnings, results, board meetings within 7 days |
| FII/DII enricher | NSE FII/DII API + SEBI FPI stats | Net flow context, FII activity classification |
| Bulk/Block enricher | NSE/BSE CSV | Recent bulk/block activity for same underlying (7 days) |
| Insider enricher | BSE insider disclosures | Insider buy/sell activity in prior 30 days |
| YouTube enricher | flow.youtube_mentions | Recent analyst mentions for same symbol |
| Telegram enricher | flow.telegram_mentions | Telegram channel activity for same symbol |
| AI narrative | Gemma/Llama (Ollama local) or Groq (free) | Descriptive narrative — never directive (ADR-0002) |

**Implementation (P2.1):** `services/enrichment/indian_context.py::IndianContextEnricher` realizes the
context rows above as 14 fields fanned out under one `asyncio.gather(..., return_exceptions=True)`,
so a slow or failing field degrades to its neutral default and never blocks delivery (B-AI-2). It
reads only derived state already in our own stores — Valkey live keys (`live:vix`, `live:spot:NIFTY`,
`live:pcr:{idx}`, `live:fii_net:today`) and ClickHouse history (`max_pain_history`, `oi_snapshots`,
`bhavcopy_daily`, `youtube_mentions`, `alternative_data`, `fii_dii_daily`) — never a broker feed, so
no raw market data is redistributed (B-DATA-1). `services/enrichment/consumer.py::EnrichmentConsumer`
bridges `flow.events` → `flow.enriched`, forwarding the original event with empty context if
enrichment raises rather than dropping a real signal. (Supersedes the ITER-001 US `Enricher` —
IV/earnings/Form4 — which remains in-tree pending removal.)

**AI narrative guardrail (ADR-0002, SEBI-framed):** Narrative describes observed data — OI buildup,
strike activity, PCR shift — and never predicts direction, names targets, or uses terms like
"bullish", "bearish", "smart money", "target", "buy", "sell". Deterministic word-list filter
(`services/advice_filter/`) blocks any directive language before publish. This is a hard
compliance requirement under SEBI IA Regulations 2013 and SEBI RA Regulations 2014.

---

## P5.G Production Subsystems (Scale Phase — ADR-0038)

The following subsystems were added in the P5 Scale phase as production-grade capabilities, executed money-core-first per ADR-0038. All are Tier-0 (founder-only) unless noted.

### Backtest + Paper-Trade (`services/backtest/`, `services/execution/`)

`services/backtest/cost_model.py` — `FnoCostModel`: India F&O all-in cost model (STT, brokerage, exchange levy, SEBI charges, stamp duty, GST) plus slippage and lot-size normalisation. Used by the production backtest engine (P5.G1) to replay ~11 signal types from `flow.events` via parameterised ClickHouse queries. Reproducibility enforced via `algo_version` + `thresholds_hash` columns. Walk-forward capability built in.

`services/execution/order_intent.py` — `OrderIntent`: immutable value object capturing a prospective trade (signal, instrument, strike, lot size, direction) derived from a classified signal. Never contains an actual order — it is the input to either the paper book or the manual-confirm hand-off.

`services/execution/paper_book.py` — `PaperBook`: records `OrderIntent` + hypothetical fill price + running P&L in the append-only `flow.paper_trade_book` ClickHouse table. This is the default and safe-by-construction simulation path. No broker connectivity. (See also GLOSSARY: **PAPER-TRADE**.)

`services/execution/broker_handoff.py` + `services/execution/broker_targets/*.py` — Multi-broker manual-confirm hand-off (ADR-0034). Produces a REST-shaped per-broker pre-fill payload for each of the 7 brokers; supports live-session failover. Every `OrderIntent` is appended to the append-only `flow.order_intent_log` table. **NEVER auto-submits an order**; founder must explicitly confirm in the broker's own UI (B-CMP-1). Founder-only.

### Confidence Calibration (`services/signals/calibration/`)

`services/signals/calibration/calibrator.py` — `Calibrator`: internal win-rate engine that compares historical signal outcomes (from `flow.events` replay) to forward price moves, then adjusts THRESHOLDS only (stored in `services/classifier/config/thresholds.toml`, the single source of truth read by both the Rust classifier and the Python `ConfidenceEngine`). Calibration history is appended to `flow.confidence_calibration_history`. **Win-rate and calibration results never surface to any external user or API** (B-AI-1, B-CMP-1, ADR-0037).

`services/classifier/config/thresholds.toml` — versioned `[confidence]` section introduced commit 38d04b8 as the single source of truth for all confidence multipliers, read by the Rust classifier (`config.rs`), the Python `ConfidenceEngine` (`services/signals/confidence.py` via `services/signals/calibration/config.py`), and the backtest. Removes the prior per-service duplication (BUG-24 and BUG-25 fixed in this commit).

### Multi-Provider AI Narrative (`services/enrichment/narrative_backends/`)

`services/enrichment/narrative_backends/` — pluggable narrative backend registry (ADR-0035). Implementations: `stub_backend.py` (CI/test default), `ollama_backend.py` (self-hosted, default for production — `AI_MODE=ollama`), `anthropic_backend.py` (claude-opus-4-8; opt-in via `NARRATIVE_BACKEND=anthropic`). `resilience.py` wraps any backend with timeout + retry + fallback-to-stub. One B-AI-1 filter chokepoint (`services/advice_filter/`) applies regardless of which backend is active — the filter is not backend-specific.

Environment variable: `NARRATIVE_BACKEND=stub|ollama|anthropic` selects the active backend at startup. Builds on ADR-0002 and ADR-0022.

### Backend Observability (`services/observability/`)

`services/observability/logging.py` — structlog JSON structured logging (replaces bare `logging`). All services emit machine-parseable JSON to stdout; Loki ingests via Docker log driver.

`services/observability/metrics.py` — Prometheus `/metrics` endpoint (via `prometheus_client`). Key metrics: signal throughput, classifier latency, delivery success rate, per-broker tick rate.

`services/observability/tracing.py` — OpenTelemetry tracing (OTLP exporter → Tempo). Distributed traces across Python services (ingestion → enrichment → delivery).

`deploy/observability/docker-compose.observability.yml` — adds Grafana, Loki, and Tempo to the Docker stack (all OSS self-hosted, ADR-0036). Imported as a Compose override; base `docker-compose.yml` unchanged.

### Caching and Performance Hardening (`services/perf/`)

`services/perf/cache_strategy.py` — `bounded_ttl`: per-key TTL with stampede guard (probabilistic early recompute, `redis SET NX` lock) on the existing Valkey instance. Prevents cache storms on high-frequency option-chain keys during expiry-day volume spikes.

`services/perf/profiling.py` — `StageProfiler`: lightweight decorator that records wall-clock time per named pipeline stage to Prometheus, enabling per-stage latency tracking without altering business logic.

This subsystem also subsumes the data-integrity fix from P5.H3 (NSE adapter `{}` silent-poisoning — BUG-28) and the data-layer index improvements from P5.H6 (BUG-43).

---

## Three-Tier Delivery Architecture

### Tier 0 — FOUNDER TIER (you, the developer)

The maximum-power configuration. All data, all signals, no restrictions, sub-500ms latency.

| Parameter | Value |
|---|---|
| Signals | All 25 signal types |
| Data source | All 5 broker APIs simultaneously + NSE hidden APIs |
| Latency | Sub-500ms (WebSocket) |
| Channels | Personal WhatsApp + Personal Telegram bot + Desktop (Pushover) |
| Filters | None — receive everything |
| Identified by | `FOUNDER_USER_IDS` env var (comma-separated internal user IDs) |

**Channel stack for FOUNDER TIER:**
1. **Personal Telegram bot** — `TelegramChannel` with personal `chat_id`. Instant.
2. **Desktop notification** — Pushover API (`PUSHOVER_USER_KEY`, `PUSHOVER_APP_TOKEN`). Sub-second.
3. **WhatsApp** — Twilio WhatsApp Business API (`WHATSAPP_ACCOUNT_SID`, `WHATSAPP_AUTH_TOKEN`).

**Founder terminal** (`services/terminal/`) — Rich-library Python CLI dashboard:
- Live panels: OI heatmap by strike, signal feed (real-time), FII/DII net flow bar, India VIX gauge, PCR dial
- WebSocket consumer subscribed to `flow.enriched` Redpanda topic
- Keyboard shortcuts: filter by underlying, signal type, toggle enrichment depth
- Run: `python -m services.terminal` (docker-compose profile: `founder`)

### Tier 1 — PUBLIC PAID TIER (₹499–999/month)

Near-real-time, core signals, confidence-filtered.

| Parameter | Value |
|---|---|
| Signals | Core 12 signals (see matrix below) |
| Data source | Kite WebSocket (single broker, via OptionPulse's account) |
| Latency | ~15 minutes delay on options tick data |
| Channels | Email (Listmonk transactional) + Public Telegram channel |
| Filters | Custom filters allowed (limited) |
| Confidence gate | `confidence >= 0.60` |
| Billing | Razorpay subscription (`RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`) |

### Tier 2 — FREE TRIAL (7 days only, then hard paywall)

EOD signals only, Nifty + BankNifty only, top 3 signals/day, acquisition funnel.

| Parameter | Value |
|---|---|
| Signals | EOD-sourced only: OI_SPIKE, BULK_DEAL, BLOCK_DEAL |
| Underlyings | NIFTY and BANKNIFTY only |
| Max signals/day | Top 3 by confidence |
| Channels | Email only (Listmonk daily digest) — no Telegram |
| Filters | None — fixed default filter |
| Confidence gate | `confidence >= 0.80` |
| Duration | 7 days from signup, then hard paywall via Postgres `trial_expires_at` |

---

## Signal-to-Tier Matrix

| # | Signal | FOUNDER | PAID | FREE TRIAL |
|---|---|---|---|---|
| 1 | OI_SPIKE | Yes (real-time) | Yes (EOD+RT) | Yes (EOD, NIFTY+BN only) |
| 2 | OI_VELOCITY | Yes | Yes | No |
| 3 | OI_DRAIN | Yes | Yes | No |
| 4 | PCR_EXTREME | Yes (real-time) | Yes (15-min delay) | No |
| 5 | PCR_TREND | Yes | No | No |
| 6 | SWEEP | Yes | No | No |
| 7 | BLOCK_DEAL | Yes | Yes (T+0) | Yes (EOD, NIFTY+BN only) |
| 8 | BULK_DEAL | Yes | Yes (T+0) | Yes (EOD, NIFTY+BN only) |
| 9 | GEX_FLIP | Yes | No | No |
| 10 | GEX_EXTREME | Yes | No | No |
| 11 | MAX_PAIN_DIVERGENCE | Yes | Yes (expiry day only) | No |
| 12 | INDIA_VIX_SPIKE | Yes | Yes | No |
| 13 | INDIA_VIX_THRESHOLD | Yes | Yes | No |
| 14 | IV_PERCENTILE_EXTREME | Yes | Yes | No |
| 15 | PUT_WRITING | Yes | Yes | No |
| 16 | CALL_WRITING | Yes | Yes | No |
| 17 | SHORT_COVER | Yes | Yes | No |
| 18 | LONG_UNWIND | Yes | Yes | No |
| 19 | FII_CAPITULATION | Yes | Yes | No |
| 20 | FII_ACCUMULATION | Yes | Yes | No |
| 21 | INSIDER_BUY | Yes | Yes (weekly digest) | No |
| 22 | DELIVERY_SPIKE | Yes | Yes (EOD) | No |
| 23 | SECTOR_ROTATION | Yes | No | No |
| 24 | EXPIRY_SETUP | Yes | Yes (Thu only) | No |
| 25 | YOUTUBE_SENTIMENT | Yes | No | No |

---

## Delivery Service (`services/delivery/`)

Python asyncio service. Consumes `EnrichedEvent` JSON from `flow.enriched`, checks `tier_mask`,
applies per-tier `AlertFilter`, fans out to tier-appropriate channels.

**Routing logic:**

```python
if event.user_id in FOUNDER_USER_IDS:
    route → TelegramChannel(personal) + PushoverChannel + WhatsAppChannel
elif user.tier == PAID and not trial_expired:
    route → ListmonkChannel(transactional) + TelegramPublicChannel
    apply: confidence >= 0.60, 15-min timestamp gate, PAID signal allowlist
elif user.tier == TRIAL and not trial_expired:
    route → ListmonkChannel(daily_digest)
    apply: is_eod==True, underlying IN (NIFTY, BANKNIFTY), top 3 by confidence, confidence >= 0.80
else:
    route → hard paywall (no delivery)
```

**Filter model (`AlertFilter`):**

- `underlyings` — allowlist of underlying symbols
- `signal_types` — allowlist of the 25 signal type names
- `option_types` — allowlist of `CE`/`PE` (empty = both)
- `expiry_series` — `weekly`, `monthly`, or empty (both)
- `min_confidence` — minimum classifier confidence (tier default or custom)
- `is_index_only` — restrict to index F&O only
- `is_eod_only` — if true, only pass Bhavcopy-sourced events
- `max_per_day` — daily signal cap (Trial = 3, Paid = unlimited, Founder = unlimited)

**Channel implementations:**

| Channel | Class | Transport |
|---|---|---|
| Personal Telegram | `TelegramChannel` | Bot API, `TELEGRAM_CHAT_ID` = personal chat |
| Public Telegram | `TelegramPublicChannel` | Bot API, `TELEGRAM_PUBLIC_CHANNEL_ID` = public channel |
| Email | `ListmonkChannel` | HTTP POST to Listmonk `/api/tx` |
| Desktop | `PushoverChannel` | Pushover HTTP API |
| WhatsApp | `WhatsAppChannel` | Twilio WhatsApp Business API |

Non-blocking: a failing channel send is logged and skipped. Channels are retried once with
exponential backoff before being marked failed for that event.

**Listmonk integration:**
- Daily digest template: top signals, OI summary, bulk/block highlights, India VIX.
- Real-time template: single event card with underlying, strike, signal type, OI change, narrative.
- Trial users: daily digest only (scheduled, not event-driven).
- Paid users: real-time transactional emails per matched filter.

**Email engine modules (`services/delivery/email/`, P3.2):**

| Module | Mode | Tier | Gates |
|---|---|---|---|
| `listmonk_client.py` | REST wrapper (`/api/tx`, `/api/campaigns`) | — | creds from `/run/secrets/` (B-SEC-1) |
| `founder_digest.py` | Campaign, 18:30 IST | Tier 0 | advice-filter on body (B-AI-1) |
| `paid_alert_emailer.py` | Transactional, near-real-time | Tier 1 | tier-gated SQL join (B-CMP-3), confidence ≥ 60, signal allowlist, **source-clearance allowlist** (B-DATA-1), daily cap 20, advice-filter (B-AI-1) |
| `trial_digest.py` | Digest, 18:00 IST + hard gate | Tier 2 | NIFTY/BANKNIFTY only, top-3, 7-day expiry via `trial_expires_at` + append-only `audit_log` (B-CMP-2), advice-filter (B-AI-1) |

- **Source-clearance gate (B-DATA-1):** the paid emailer only routes signals whose source ToS permits commercial redistribution (`PAID_CLEARED_SOURCES` — Kite [PRB-003 closed] + NSE Bhavcopy [public domain]; nse_hidden/shoonya/alice/bse stay blocked until PRB-002/004/005/006 close). Default-deny on unknown source.
- **Implementation notes:** HTTP via `requests` (sync; `aiohttp` not in the delivery image), templates rendered with stdlib `string.Template` (no Jinja2 dependency), email copy uses "alert(s)" because the advice-filter bans `signal(s)` as a directive verb (B-AI-1). The 7-day gate sets `trial_expires_at` rather than an invalid `tier='trial_expired'` (the `003` CHECK allows only founder/paid/trial).

---

## Frontend Tier (`web/` + `services/api/`)

First frontend service; added in FE1 phase (ADR-0025). Self-hosted in the existing Docker/Gitea stack — no Vercel, no managed hosting.

**Stack (scaffold landed FE1.3).** Next.js **16** (App Router, TypeScript 5, React 19), Node 20+ runner, `web/` top-level directory. Reads **only** the OptionPulse backend over HTTP — never touches Redpanda, ClickHouse, or Valkey directly. Lint is ESLint 9 flat config (`web/eslint.config.mjs`, eslint-config-next@16 native flat entrypoints); unit tests are vitest. UI is the Swiss/International light-theme, single-red-accent direction (ADR-0025) — established inline at FE1.3, full token system in FE1.6.

**Rendering — Next.js App Router (RSC + streaming SSR).** Server Components resolve tier at the render boundary; lower-tier numeric values are never serialised into SSR HTML or hydration JSON. First-class `metadata`/`sitemap.ts`/`robots.ts` cover SEO/AEO/GEO discoverability. **FE1.3 (landed):** the SSR landing page emits `Organization` + `WebApplication` JSON-LD, OpenGraph, and a canonical tag; `/sitemap.xml`, `/robots.txt`, and `/llms.txt` are served; `web/lib/advice_copy_check.ts` + its vitest test are the B-AI-1 descriptive-only copy gate over all UI/SEO/JSON-LD strings.

**SSO — BFF (Backend-for-Frontend).** Next.js server route handlers drive the existing `AuthentikClient` OIDC Authorization-Code + PKCE flow. The browser holds only a short-lived `httpOnly`/`Secure`/`SameSite=Lax` session cookie — no client_secret, API key, or token ever reaches the client bundle (B-SEC-1). Tier is re-derived server-side from the DB via `TierGuard` (fail-closed), never trusted from the Authentik claim alone. **FE1.4 (landed):** the frontend wiring — `web/app/(auth)/{login,callback,logout}/route.ts` are thin proxies to the FE1.1 backend `/auth/*` routes (re-emitting the backend `Set-Cookie` first-party so `op_session`/`op_oauth` are first-party to the dashboard origin; the code exchange, tokens, and PKCE verifier stay server-side); `web/lib/api.ts` is the server-only BFF proxy (`API_BASE` from server-only `OP_API_BASE`, never `NEXT_PUBLIC_*`; forwards the session cookie to the backend, never to the client — B-SEC-1); `web/lib/session.ts` resolves tier by forwarding the cookie to `/auth/me` and **fails closed to `anon`** on a missing cookie / non-200 / parse error / network error / unrecognised tier (`normalizeTier` whitelists `founder`/`paid`/`trial` only — never elevates, mirroring the backend `TierGuard`, B-CMP-3); `web/middleware.ts` presence-checks the session cookie on `/dashboard/*` and redirects to `/login` if absent (a UX convenience gate only — every gated page re-derives tier via `getSession()` as the authority; the public SEO surface is unmatched so anon still renders). No backend change, no migration.

**FastAPI app assembly (`services/api/app.py`).** FE1 assembles the unmounted router factories that P3 built as stubs into a concrete running `FastAPI()` app. **FE1.1 (landed):** `create_app(routers, *, cors_origins)` mounts any pre-built routers, locks `CORSMiddleware` to an explicit `DASHBOARD_ORIGIN` allowlist (fails closed on `*`/empty, B-SEC-1), and adds `/healthz`; `services/api/auth/routes.py` adds the Authentik OIDC Authorization-Code + PKCE session routes (`/auth/login`, `/auth/callback`, `/auth/logout`, `/auth/me`) over a signed `op_session` cookie; `services/api/auth/session_user.py` provides the concrete `get_session_user` (HMAC-signed cookie → `SessionUser`). **FE1.2 (landed):** `build_app()` mounts the `signals` (`/api/v1/signals/{live,eod}`), `dashboard`, and `stream` routers over their concrete readers (`services/api/readers.py`), wiring a Valkey + ClickHouse client (lazy `redis`/`clickhouse_connect`). All backend glue — no new business logic, no migration.

**Real-time feed — SSE `GET /api/v1/signals/stream`.** Unidirectional server-to-client `text/event-stream` consuming `flow.enriched` (Redpanda; aiokafka lazy-imported). Every event is gated through `readers.event_visible_to` (founder-all; other tiers constrained to ToS-cleared sources per ADR-0023 `PAID_CLEARED_SOURCES`, then per-signal `TierGuard.can_access_signal`) **before serialisation**; the loop re-resolves tier per event and honours a bounded connection TTL so a lapsed or day-7-expired trial stops receiving paid data mid-stream and must reconnect (B-CMP-3 / B-DATA-1). Added in FE1.2. **FE1.5 (landed) — the browser client:** `web/lib/sse.ts` `openSignalStream` wraps `EventSource` with exponential-backoff reconnect, a connection-status callback (non-blocking degraded state), and best-effort `Last-Event-ID` resume; it uses a same-origin relative path so the reverse proxy carries the httpOnly `op_session` cookie (`withCredentials`) — no token in the client bundle (B-SEC-1).

**Signal-feed view (`web/app/dashboard/feed/page.tsx`, FE1.5).** Server Component (`force-dynamic`) that resolves tier via `getSession()` and fetches **only the entitled feed** — `/api/v1/signals/live` for paid/founder, `/api/v1/signals/eod` for trial, nothing for anon — so a lower tier's response/DOM/hydration JSON never carries a paid numeric (B-CMP-3, enforced at the SSR boundary). The pure `selectFeedForTier` (in `web/components/SignalFeed.tsx`) routes founder/paid→live, trial→EOD-top-3-only, anon→locked; `SignalFeed` subscribes to the SSE wrapper in live mode and prepends descriptive events; `LockedPanel` renders a category+symbol teaser only (never a numeric); `ConnectionStatus` is an ARIA live-region degraded-state indicator. All feed copy is descriptive-only and asserted by the FE1.5 vitest battery (B-AI-1).

**Dashboard views (`web/app/dashboard/{indicators,heatmap,option-chain}/page.tsx`, FE1.6).** The remaining views over the FE1.2 read endpoints — VIX/PCR/GEX/max-pain indicator panels, OI heatmap, option-chain table. All are **server-rendered (no `"use client"`)** so a locked tier ships zero client payload. Each page resolves tier via `getSession()` and, for a **non-entitled** tier, renders LOCKED **without fetching** (no restricted numeric enters the response/DOM — B-CMP-3); an entitled tier fetches via `bffFetch` and renders measured values or a `ComingSoon` shell where no derived state exists (B-AI-3). The shared pure **`gatePanel`** (in `web/components/IndicatorPanel.tsx`) normalizes the backend `{status:"ok"|"locked"|"coming_soon"}` shape, carrying the numeric/array `data` **only** on `status==="ok"` (a locked response drops any stray numeric — defense-in-depth) and failing closed to `coming_soon` otherwise; `isPanelEntitled` mirrors the backend `PANEL_MIN_TIER` (founder/paid). `OIHeatmap`/`OptionChainTable` render accessible tables (`scope`/`<caption>`/sr-only, magnitude-only red intensity — not a directional colour, B-AI-1). `web/app/globals.css` adds the a11y/responsive tokens (`:focus-visible` outline, `op-sr-only`, responsive grid + table-scroll, `prefers-reduced-motion`). **FE1.6 completes FE1 (FE1.1–FE1.6 Done) → FE1 is build-complete.**

**Alert-management surface (`web/app/dashboard/{filters,history,preferences}/page.tsx`, FE3 — ADR-0027, forged 2026-06-17).** The first frontend surface that **mutates** subscriber-owned state. A Tier 1 (paid) / founder subscriber manages their **own** alert filters (over the PAID.2 `user_filters` CRUD in `services/api/routers/filters.py`), browses their tier-permitted signal history (over the FE1.2 read endpoints), and views delivery preferences (read-only). All writes flow through **Next.js BFF route handlers** (`web/app/api/filters/*`) that re-derive tier server-side (`getSession()`) and proxy to FastAPI via `bffFetch` — the cookie / `OP_API_BASE` never enter the client bundle (B-SEC-1). The **FastAPI** endpoints stay authoritative for tier gating (`require_tier('paid')`), **owner-scoping** (`user_id` from the verified session, `WHERE id AND user_id` — IDOR closed server-side, never a client-supplied id), and allowlist validation (paid universe + `ALLOWED_SIGNAL_TYPES`). FE3.1 adds the missing owner-scoped `PUT /api/v1/filters/{id}` (edit) and **mounts the `filters` router in `build_app()`** (it was never wired). Trial/anon get a locked teaser rendered **before any fetch** (no paid data in the DOM/hydration — B-CMP-3); all copy passes `web/lib/advice_copy_check.ts` (B-AI-1). No DB migration (`user_filters` exists, migration 003); delivery-preference **writes** are out of scope (read-only). Builds on ADR-0025, does not supersede it. FE3.3 adds the signal-history browse view (`SignalHistory` — controls narrow **only within** the tier-entitled fetched window via `selectHistoryForTier`/`filterSignals`; a per-row `screenNarrative` defence-in-depth re-screens each narrative through `advice_copy_check` and withholds any surviving directive token — B-AI-1). FE3.4 adds the **read-only** delivery-preferences view (`DeliveryPreferences` — `deliveryStateForTier` derives email + Telegram channel state from the server-resolved tier and returns nothing for trial/anon; `DAILY_EMAIL_CAP = 20` mirrors the backend `MAX_EMAILS_PER_DAY_PER_SUBSCRIBER`; no client write path) plus a dashboard nav (`web/app/dashboard/layout.tsx`, `NAV_LINKS`) linking the three surfaces — each route stays independently SSR tier-gated, so the nav grants no access. **FE3 build-complete 2026-06-17 (FE3.1–FE3.4)** → ready for `FLOW: advance` to Scale (P5).

**Weekly PDF report service (`services/reports/`, FE2 — ADR-0026).** `WeeklyReportGenerator` queries ClickHouse for the week's top signals (filtered to `PAID_CLEARED_SOURCES` imported from `paid_alert_emailer` — never duplicated; B-DATA-1/ADR-0023), FII/DII weekly net flow (`flow.fii_dii_daily`), and expiry analysis (`flow.max_pain_history`/`flow.oi_snapshots`). Renders `templates/pdf/weekly_report.html` (Jinja2) to PDF bytes via **WeasyPrint** (lazy-imported; no headless browser; no new Docker image — ADR-0026). Every dynamic text block passes `FILTER.is_safe()` with safe-fallback on violation (B-AI-1). `WeeklyReportDelivery` orchestrates: APScheduler `CronTrigger(day_of_week='sun', hour=19, timezone='Asia/Kolkata')` lazy-imported; a **two-stage, fail-closed, send-time tier gate** — a tier-gated SQL join (`tier='paid' AND status='active'` AND not lapsed) then a per-candidate `TierGuard.get_user_tier(uid)=='paid'` re-confirmation (a mid-batch downgrade or any tier-check error excludes the recipient; B-CMP-3); `ListmonkClient.create_campaign(name, subject, list_ids=[PAID_LIST_ID], template_id, body)` targeting the paid subscriber list (the PDF **binary attachment** via Listmonk media-upload is deferred to a follow-up — FE2.2 wires the gated+audited send path and audits the PDF size); `ComplianceStore.audit(action='weekly_pdf_sent')` INSERT-only on a confirmed send, **none on a Listmonk failure** (B-CMP-2). No new Docker image, no migration, no new data source. **FE2 build-complete 2026-06-16 (FE2.1–FE2.3)** — validated end-to-end by `tests/e2e/test_fe2_pdf_e2e.py` (real generator+delivery over fakes: `%PDF` magic, advice-filter source-scan of the rendered HTML, send-time tier exclusion, single INSERT-only audit), run in the `lint-reports` CI job. The PDF **binary attachment** to the Listmonk campaign is deferred (needs a `ListmonkClient` media-upload extension).

**Tier-gated read endpoints (`services/api/routers/dashboard.py`).** `GET /api/v1/dashboard/{vix,pcr,gex,max-pain,oi,option-chain}` read existing derived state (Valkey `live:vix`/`live:pcr:*`/`gex:total:*`→`gex:prev:*`, ClickHouse `flow.oi_snapshots`/`flow.max_pain_history`) via `readers.py`. Each panel passes through `gate_panel`: the numeric is **computed only for an entitled tier** (founder/paid), so a `locked` teaser (trial/expired — category + symbol label only) structurally cannot leak a restricted value (B-CMP-3); a panel with no backing state returns a `coming_soon` shell, never a fabricated number (B-AI-3).

**Frontend CI job (landed FE1.3).** `.gitea/workflows/frontend.yml`: `npm ci` → ESLint → `tsc --noEmit` → `next build` → vitest, path-filtered to `web/**` (+ the workflow file) on the `node:20-bullseye` runner. Runs independently from the Python/Rust CI jobs (Gitea Actions only — never `.github/workflows`).

---

## Auth Service (`services/api/auth/`)

Authentik is the primary identity provider (docker-compose: `authentik` + `authentik-worker`, port 9100).

**Components:**

- `AuthentikClient` — OIDC authorization code flow; exchanges codes for tokens; fetches user claims via `/application/o/userinfo/`; introspects tokens. Fail-closed on error.
- `DiscordOAuth` — OAuth2 for linking Discord account to an already-authenticated Authentik user. Discord is not the primary IdP. Resolves both new unique-username format and legacy `user#1234`.
- `SessionStore` — Postgres persistence for `users` and `linked_identities`.
- `TierGuard` — the load-bearing B-CMP-3 access layer; classifies every user `founder`/`paid`/`trial`/`trial_expired` (fail-closed) and gates routes (`require_tier`) and individual signals (`can_access_signal`).
- `APIKeyManager` — programmatic-access keys for paid subscribers (Whale sub-tier). Keys are stored as SHA-256 hashes only (plaintext shown once — B-SEC-1); `check_rate_limit` enforces a Valkey per-minute fixed window (**founder unlimited, paid 60/min, trial 10/min**, unknown tier → most restrictive, fail-closed); max 3 active keys per user.
- `dependencies.py` — FastAPI dependency combining session auth (browser) with API-key auth (programmatic), **preferring the session** when both are present; falls back to `X-Api-Key` (401 missing/invalid, 429 rate-limited).

**Postgres tables:**

- `users` — keyed on Authentik subject (`user_id`); stores email, username, tier, `trial_expires_at`.
- `linked_identities` — one row per `(user_id, provider)` pair; UNIQUE constraint prevents duplicate links.
- `api_keys` — programmatic-access keys (`key_hash` SHA-256 UNIQUE, `user_id` → `users`, `tier`, `last_used_at`, `request_count`, `is_active`); plaintext is never stored. Not append-only — revocation flips `is_active`.
- `status_attestations` — append-only subscriber status audit (B-CMP-2).
- `audit_log` — append-only event audit (B-CMP-2).

---

## Components

| Component | Tech | Notes |
|---|---|---|
| Ingestion | Python asyncio | MultiProviderRegistry: 7-broker stack (Kite primary + 6 failover brokers incl. Shoonya/AliceBlue) + MCX commodity adapter + NSE hidden APIs + YouTube/Telegram/Reddit adapters |
| Classifier | Rust | 25 signal types; lot-size aware; per-underlying EMA normalisation; `tier_mask` assignment |
| Enrichment | Python | GEX + max pain + OI/IV/PCR/VIX/corporate/FII + YouTube/Telegram context + descriptive AI narrative |
| Delivery | Python | 3-tier routing (FOUNDER/PAID/TRIAL); multi-channel fan-out; idempotent; Razorpay billing gate |
| Founder terminal | Python (Rich) | Live CLI dashboard; Redpanda WebSocket consumer; OI heatmap, signal feed, FII/DII, VIX, PCR panels |
| Web dashboard | Next.js (App Router) | SSR tier-aware dashboard (`web/`); BFF session routes; SSE signal stream; self-hosted in Docker/Gitea |
| Weekly PDF report | Python + WeasyPrint | `services/reports/` — Sunday 19:00 IST; ClickHouse → Jinja2 → PDF; Listmonk campaign; Tier 1 only (ADR-0026) |
| FastAPI backend | Python (FastAPI) | `services/api/app.py` assembles all router factories; CORS locked to dashboard origin; Authentik session routes + SSE `/api/v1/signals/stream` |
| Backtest engine | Python | `services/backtest/cost_model.py` `FnoCostModel`; India F&O all-in costs; ~11 replayable signal types; parameterised ClickHouse queries; walk-forward (P5.G1) |
| Paper-trade / execution | Python | `services/execution/order_intent.py` + `paper_book.py` (append-only simulation); `broker_handoff.py` + `broker_targets/` (7-broker manual-confirm pre-fill, NEVER auto-submits — ADR-0034); founder-only |
| Confidence calibration | Python | `services/signals/calibration/calibrator.py` — internal win-rate calibration; updates `thresholds.toml` only; results never surface (ADR-0037) |
| AI narrative backends | Python | `services/enrichment/narrative_backends/` — stub/ollama/anthropic registry; single B-AI-1 chokepoint regardless of backend (ADR-0035) |
| Observability | Python + OTel | `services/observability/` — structlog JSON + Prometheus /metrics + OpenTelemetry tracing; Grafana/Loki/Tempo overlay (ADR-0036) |
| Perf / cache hardening | Python | `services/perf/` — `bounded_ttl` stampede guard + `StageProfiler` on Valkey (P5.G7) |
| State | PostgreSQL | users, billing, trial expiry, append-only compliance tables |
| Flow store | ClickHouse | 12 MergeTree tables; partitioned by month; ordered by (underlying_index, ts) |
| Email | Listmonk (self-hosted) | Daily digest (Trial) + real-time transactional (Paid) + Founder digest |
| Hot cache | Valkey | NSE API response cache, dedup windows, rate limit counters |
| Cold storage | MinIO | Raw event archive, Bhavcopy archive, replay buffer |
| Stream | Redpanda | flow.raw → flow.events → flow.enriched; Kafka-compatible |
| Auth / SSO | Authentik | OIDC provider; Discord linking; session management; BFF pattern for dashboard |
| Metrics | Prometheus + Grafana | Pipeline throughput, signal counts, classifier latency, delivery success rates |
| Logs | Loki | Aggregated logs from all services |
| CI | Gitea Actions | Self-hosted; zero metered minutes; Python/Rust jobs + separate Node/Next.js frontend job |

---

## SEBI Compliance (replaces OPRA compliance)

| Guardrail | Rule | Enforcement |
|---|---|---|
| Descriptive-only AI | SEBI IA Regs 2013 — data product, NOT investment adviser | `advice_filter` service; deterministic word-list block |
| No research report framing | SEBI RA Regs 2014 — narratives describe data, not analyse securities | Prompt template; filter block |
| Append-only audit | ADR-0003 — `status_attestations` + `audit_log` never UPDATE/DELETE | Postgres trigger + CI lint |
| Subscriber gating | ADR-0003 — tier enforced at delivery layer via `tier_mask` + Postgres tier field | `subscriber_status` check at delivery |
| Trial expiry | `trial_expires_at` in Postgres; hard paywall at 7 days | Checked at every delivery routing decision |
| No standing credentials | ADR-0004 — secrets via secret manager | CI secret scan |

NSE Bhavcopy: public domain — no redistribution license required.
Zerodha Kite API: personal and commercial use permitted per Zerodha ToS for subscribers.
NSE Hidden APIs: used by dozens of OSS projects; publicly accessible; no auth required.

---

## Docker Compose Services

All services self-hosted in Docker — zero metered caps (ADR-0004).

| Service | Image | Purpose |
|---|---|---|
| postgres | postgres:16-alpine | Relational state: users, billing, trial expiry, compliance tables |
| clickhouse | clickhouse-server:24-alpine | 12-table flow event time-series store |
| valkey | valkey:8-alpine | Hot cache (NSE API TTL), dedup windows, rate limit counters |
| redpanda | redpandadata/redpanda | Kafka-compatible stream (flow.raw / flow.events / flow.enriched) |
| minio | minio/minio | S3-compatible cold storage (Bhavcopy archive, raw feed, replay) |
| listmonk | listmonk/listmonk | Self-hosted email: daily digest (Trial) + transactional (Paid) |
| prometheus | prom/prometheus | Metrics scrape + storage |
| grafana | grafana-oss | Dashboards: signal volume, OI heatmap, classifier confidence, delivery rates |
| loki | grafana/loki | Log aggregation |
| authentik | goauthentik/server | Identity provider + SSO (server + worker), port 9100 |
| gitea | gitea/gitea | Self-hosted Git + Gitea Actions CI |
| ollama | ollama/ollama | Local LLM runtime for AI narrative generation (Llama3 / Gemma) |

Port notes: MinIO S3 API on `9002` (avoids ClickHouse native TCP on 9000).
Listmonk default on `9003` (avoids MinIO). Authentik on `9100`.

### Key Environment Variables

```env
# Broker APIs (5-broker jugaad stack)
KITE_API_KEY=           KITE_API_SECRET=
UPSTOX_API_KEY=         UPSTOX_SECRET=
DHAN_CLIENT_ID=         DHAN_TOKEN=
FYERS_CLIENT_ID=        FYERS_SECRET=
ANGEL_API_KEY=          ANGEL_CLIENT_ID=       ANGEL_TOTP_SECRET=

# Broker APIs — Extended jugaad stack
SHOONYA_USER=           SHOONYA_PASSWORD=      SHOONYA_TOTP_SECRET=
ALICE_USER_ID=          ALICE_API_KEY=         ALICE_PASSWORD=

# MCX Commodity F&O
MCX_BROKER=kite         # or shoonya — which broker to use for MCX segment

# Intelligence adapters
TELEGRAM_API_ID=        TELEGRAM_API_HASH=
YOUTUBE_CHANNEL_IDS=UC...,...   # comma-separated YouTube channel IDs

# Delivery channels — Founder Tier
FOUNDER_USER_IDS=       # comma-separated internal user IDs
TELEGRAM_CHAT_ID=       # personal Telegram chat ID
PUSHOVER_USER_KEY=      PUSHOVER_APP_TOKEN=
WHATSAPP_ACCOUNT_SID=   WHATSAPP_AUTH_TOKEN=

# Delivery channels — Paid/Trial Tier
TELEGRAM_PUBLIC_CHANNEL_ID=
LISTMONK_URL=           LISTMONK_USERNAME=     LISTMONK_PASSWORD=

# Billing
RAZORPAY_KEY_ID=        RAZORPAY_KEY_SECRET=

# AI narrative
AI_MODE=ollama          # or "groq"
GROQ_API_KEY=           # if AI_MODE=groq
OLLAMA_MODEL=llama3.2

# Data source selection
DATA_VENDOR=kite        # or "nse_free" for EOD-only mode
```

---

## Market Data Abstraction Layer

```text
DATA_VENDOR env var
     |
     v
services/ingestion/market_data/registry.py  ← single swap point
     |
     +-- MultiProviderRegistry (default for FOUNDER TIER)
     |     Primary: KiteAdapter (kite)
     |     Failover chain: upstox → dhan → fyers → angel_one
     |     Always-on: NSEHiddenAPIAdapter (independent, rate-limited)
     |     Always-on: BhavCopyAdapter (EOD, post-market)
     |     Always-on: BulkBlockAdapter (intraday + EOD)
     |     Async: YouTubeIntelAdapter
     |     Async: TelegramIntelAdapter
     |     Async: RedditSentimentAdapter
     |
     +-- nse_free (DATA_VENDOR=nse_free, Trial/development mode)
           BhavCopyAdapter + NSEHiddenAPIAdapter + BulkBlockAdapter only
```

**Two-layer data strategy (ADR-0009):**

| Layer | Source | Latency | Cost | Tier |
|---|---|---|---|---|
| Layer 1: EOD | NSE Bhavcopy + NSE hidden APIs + Bulk/Block | T+0 to T+1 | Free | Trial + Paid (supplement) |
| Layer 2: Real-time | 5 broker APIs (Kite primary + failover) | Sub-500ms | Free (account) | FOUNDER + Paid |

**Production swap:** `DATA_VENDOR=kite` + Kite API credentials in secret manager + restart ingestion.
Zero application code changes required.
